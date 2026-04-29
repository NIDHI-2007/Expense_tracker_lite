import calendar
import csv
import functools
import io
import os
from datetime import date, datetime, timedelta

from flask import Flask, Response, flash, redirect, render_template, request as flask_request, session, url_for
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import extract, func, or_, text
from werkzeug.security import check_password_hash, generate_password_hash

from request import parse_month, parse_transaction_form


app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "your_secret_key")
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///expense.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)
RECURRENCE_FREQUENCIES = {"weekly", "monthly", "yearly"}


class User(db.Model):
    __tablename__ = "user"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(100), nullable=False, unique=True)
    email = db.Column(db.String(120), nullable=False, unique=True)
    password = db.Column(db.String(200), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    budget_limit = db.Column(db.Float, nullable=True)

    expenses = db.relationship("Expense", backref="user", lazy=True)


class Expense(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    type = db.Column(db.String(20), nullable=False)
    category = db.Column(db.String(50), nullable=False)
    date = db.Column(db.Date, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    is_recurring = db.Column(db.Boolean, default=False, nullable=False)
    recurrence_frequency = db.Column(db.String(20), nullable=True)
    recurrence_end_date = db.Column(db.Date, nullable=True)
    source_expense_id = db.Column(db.Integer, nullable=True)
    last_generated_date = db.Column(db.Date, nullable=True)


def login_required(view):
    @functools.wraps(view)
    def wrapped_view(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return wrapped_view


def ensure_schema():
    db.create_all()

    user_columns = get_table_columns("user")
    if "budget_limit" not in user_columns:
        db.session.execute(text("ALTER TABLE user ADD COLUMN budget_limit FLOAT"))

    expense_columns = get_table_columns("expense")
    if "is_recurring" not in expense_columns:
        db.session.execute(text("ALTER TABLE expense ADD COLUMN is_recurring BOOLEAN NOT NULL DEFAULT 0"))
    if "recurrence_frequency" not in expense_columns:
        db.session.execute(text("ALTER TABLE expense ADD COLUMN recurrence_frequency VARCHAR(20)"))
    if "recurrence_end_date" not in expense_columns:
        db.session.execute(text("ALTER TABLE expense ADD COLUMN recurrence_end_date DATE"))
    if "source_expense_id" not in expense_columns:
        db.session.execute(text("ALTER TABLE expense ADD COLUMN source_expense_id INTEGER"))
    if "last_generated_date" not in expense_columns:
        db.session.execute(text("ALTER TABLE expense ADD COLUMN last_generated_date DATE"))

    db.session.commit()


def get_table_columns(table_name):
    rows = db.session.execute(text(f"PRAGMA table_info({table_name})")).fetchall()
    return {row[1] for row in rows}


def get_current_user():
    user_id = session.get("user_id")
    if not user_id:
        return None

    user = db.session.get(User, user_id)
    if not user:
        session.clear()
        return None

    return user


def verify_password(stored_password, password):
    if stored_password.startswith("pbkdf2:") or stored_password.startswith("scrypt:"):
        return check_password_hash(stored_password, password)
    return stored_password == password


def get_next_date(current_date, frequency):
    if frequency == "weekly":
        return current_date + timedelta(days=7)

    if frequency == "monthly":
        year = current_date.year
        month = current_date.month + 1
        if month == 13:
            month = 1
            year += 1
        last_day = calendar.monthrange(year, month)[1]
        return current_date.replace(year=year, month=month, day=min(current_date.day, last_day))

    if frequency == "yearly":
        try:
            return current_date.replace(year=current_date.year + 1)
        except ValueError:
            return current_date.replace(year=current_date.year + 1, month=2, day=28)

    raise ValueError("Unsupported recurring frequency.")


def materialize_recurring_transactions(user_id):
    templates = (
        Expense.query.filter_by(user_id=user_id, is_recurring=True, source_expense_id=None)
        .order_by(Expense.id.asc())
        .all()
    )

    today = date.today()
    changed = False

    for template in templates:
        if template.recurrence_frequency not in RECURRENCE_FREQUENCIES:
            continue

        last_generated = template.last_generated_date or template.date
        next_date = get_next_date(last_generated, template.recurrence_frequency)

        while next_date <= today:
            if template.recurrence_end_date and next_date > template.recurrence_end_date:
                break

            exists = Expense.query.filter_by(
                user_id=user_id,
                source_expense_id=template.id,
                date=next_date,
            ).first()

            if not exists:
                db.session.add(
                    Expense(
                        title=template.title,
                        amount=template.amount,
                        type=template.type,
                        category=template.category,
                        date=next_date,
                        user_id=user_id,
                        is_recurring=False,
                        recurrence_frequency=None,
                        recurrence_end_date=None,
                        source_expense_id=template.id,
                        last_generated_date=None,
                    )
                )
                changed = True

            template.last_generated_date = next_date
            changed = True
            next_date = get_next_date(next_date, template.recurrence_frequency)

    if changed:
        db.session.commit()


def build_query(search, filter_type, sort, user_id):
    query = Expense.query.filter_by(user_id=user_id)

    if search:
        query = query.filter(Expense.title.ilike(f"%{search}%"))

    if filter_type == "income":
        query = query.filter(Expense.type == "income")
    elif filter_type == "expense":
        query = query.filter(Expense.type == "expense")
    else:
        filter_type = "all"

    if sort == "old":
        query = query.order_by(Expense.date.asc(), Expense.id.asc())
    elif sort == "amount":
        query = query.order_by(Expense.amount.desc(), Expense.date.desc(), Expense.id.desc())
    else:
        sort = "new"
        query = query.order_by(Expense.date.desc(), Expense.id.desc())

    return query, filter_type, sort


def build_budget_context(budget_limit, monthly_expense):
    if not budget_limit or budget_limit <= 0:
        return {
            "budget_limit": None,
            "budget_remaining": None,
            "budget_progress": 0,
            "budget_status": "neutral",
            "budget_message": "Set a monthly budget limit to track overspending.",
        }

    budget_remaining = budget_limit - monthly_expense
    budget_progress = min((monthly_expense / budget_limit) * 100, 100)

    if monthly_expense > budget_limit:
        budget_status = "danger"
        budget_message = f"Budget exceeded by Rs. {monthly_expense - budget_limit:.2f} this month."
    elif monthly_expense >= budget_limit * 0.8:
        budget_status = "warning"
        budget_message = f"Budget warning: you have used {budget_progress:.1f}% of your monthly limit."
    else:
        budget_status = "safe"
        budget_message = f"You still have Rs. {budget_remaining:.2f} left in this month's budget."

    return {
        "budget_limit": budget_limit,
        "budget_remaining": budget_remaining,
        "budget_progress": budget_progress,
        "budget_status": budget_status,
        "budget_message": budget_message,
    }


def get_export_filename(extension, selected_month):
    return f"expense-tracker-{selected_month}.{extension}"


def get_export_data(user_id):
    search = flask_request.args.get("search", "").strip()
    sort = flask_request.args.get("sort", "new").strip()
    filter_type = flask_request.args.get("filter", "all").strip().lower()
    selected_month, _, _ = parse_month(flask_request.args.get("month"))
    query, filter_type, sort = build_query(search, filter_type, sort, user_id)

    return {
        "expenses": query.all(),
        "search": search,
        "sort": sort,
        "filter_type": filter_type,
        "selected_month": selected_month,
    }


def redirect_to_dashboard():
    return redirect(
        url_for(
            "index",
            search=flask_request.args.get("search", ""),
            sort=flask_request.args.get("sort", "new"),
            filter=flask_request.args.get("filter", "all"),
            month=flask_request.args.get("month", ""),
        )
    )


@app.route("/")
@login_required
def index():
    user = get_current_user()
    if not user:
        return redirect(url_for("login"))

    materialize_recurring_transactions(user.id)

    search = flask_request.args.get("search", "").strip()
    sort = flask_request.args.get("sort", "new").strip()
    filter_type = flask_request.args.get("filter", "all").strip().lower()
    selected_month, year, month = parse_month(flask_request.args.get("month"))

    query, filter_type, sort = build_query(search, filter_type, sort, user.id)
    expenses = query.all()

    income = sum(item.amount for item in expenses if item.type == "income")
    expense_total = sum(item.amount for item in expenses if item.type == "expense")
    balance = income - expense_total

    monthly_expenses = (
        Expense.query.filter(
            Expense.user_id == user.id,
            extract("year", Expense.date) == year,
            extract("month", Expense.date) == month,
        )
        .order_by(Expense.date.desc(), Expense.id.desc())
        .all()
    )

    monthly_income = sum(item.amount for item in monthly_expenses if item.type == "income")
    monthly_expense = sum(item.amount for item in monthly_expenses if item.type == "expense")
    monthly_balance = monthly_income - monthly_expense

    category_rows = (
        db.session.query(Expense.category, func.sum(Expense.amount))
        .filter(
            Expense.user_id == user.id,
            Expense.type == "expense",
            extract("year", Expense.date) == year,
            extract("month", Expense.date) == month,
        )
        .group_by(Expense.category)
        .order_by(func.sum(Expense.amount).desc())
        .all()
    )
    labels = [row[0] for row in category_rows]
    values = [float(row[1]) for row in category_rows]

    trend_rows = (
        db.session.query(
            extract("year", Expense.date).label("year"),
            extract("month", Expense.date).label("month"),
            func.sum(Expense.amount).label("total"),
        )
        .filter(Expense.user_id == user.id, Expense.type == "expense")
        .group_by(extract("year", Expense.date), extract("month", Expense.date))
        .order_by(extract("year", Expense.date), extract("month", Expense.date))
        .all()
    )
    trend_labels = [f"{calendar.month_abbr[int(row.month)]} {int(row.year)}" for row in trend_rows]
    trend_values = [float(row.total) for row in trend_rows]

    budget_context = build_budget_context(user.budget_limit, monthly_expense)

    return render_template(
        "index.html",
        expenses=expenses,
        income=income,
        expense=expense_total,
        balance=balance,
        selected_month=selected_month,
        monthly_income=monthly_income,
        monthly_expense=monthly_expense,
        monthly_balance=monthly_balance,
        labels=labels,
        values=values,
        search=search,
        sort=sort,
        filter_type=filter_type,
        bar_labels=trend_labels,
        bar_values=trend_values,
        line_labels=trend_labels,
        line_values=trend_values,
        budget_limit=budget_context["budget_limit"],
        budget_remaining=budget_context["budget_remaining"],
        budget_progress=budget_context["budget_progress"],
        budget_status=budget_context["budget_status"],
        budget_message=budget_context["budget_message"],
    )


@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_id"):
        return redirect(url_for("index"))

    if flask_request.method == "POST":
        identifier = flask_request.form.get("email", "").strip().lower()
        password = flask_request.form.get("password", "")

        user = User.query.filter(
            or_(func.lower(User.email) == identifier, func.lower(User.username) == identifier)
        ).first()

        if not user or not verify_password(user.password, password):
            flash("Invalid email/username or password.", "error")
            return render_template("login.html")

        session["user_id"] = user.id
        return redirect(url_for("index"))

    return render_template("login.html")


@app.route("/signup", methods=["GET", "POST"])
def signup():
    if session.get("user_id"):
        return redirect(url_for("index"))

    if flask_request.method == "POST":
        username = flask_request.form.get("username", "").strip()
        email = flask_request.form.get("email", "").strip().lower()
        password = flask_request.form.get("password", "")

        if not username or not email or not password:
            flash("All fields are required.", "error")
            return render_template("signup.html")

        exists = User.query.filter(
            or_(func.lower(User.email) == email, func.lower(User.username) == username.lower())
        ).first()
        if exists:
            flash("Email or username already exists.", "error")
            return render_template("signup.html")

        user = User(
            username=username,
            email=email,
            password=generate_password_hash(password),
        )
        db.session.add(user)
        db.session.commit()

        flash("Account created successfully. Please log in.", "success")
        return redirect(url_for("login"))

    return render_template("signup.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/budget", methods=["POST"])
@login_required
def update_budget():
    user = get_current_user()
    if not user:
        return redirect(url_for("login"))

    budget_text = flask_request.form.get("budget_limit", "").strip()

    if not budget_text:
        user.budget_limit = None
        db.session.commit()
        flash("Monthly budget limit cleared.", "success")
        return redirect(url_for("index"))

    try:
        budget_limit = float(budget_text)
    except ValueError:
        flash("Budget limit must be a valid number.", "error")
        return redirect(url_for("index"))

    if budget_limit <= 0:
        flash("Budget limit must be greater than zero.", "error")
        return redirect(url_for("index"))

    user.budget_limit = budget_limit
    db.session.commit()
    flash("Monthly budget limit updated.", "success")
    return redirect(url_for("index"))


@app.route("/add", methods=["POST"])
@login_required
def add():
    user = get_current_user()
    if not user:
        return redirect(url_for("login"))

    try:
        data = parse_transaction_form(flask_request.form, RECURRENCE_FREQUENCIES)
    except ValueError as error:
        flash(str(error), "error")
        return redirect(url_for("index"))

    expense = Expense(
        title=data["title"],
        amount=data["amount"],
        type=data["type"],
        category=data["category"],
        date=data["date"],
        user_id=user.id,
        is_recurring=data["is_recurring"],
        recurrence_frequency=data["recurrence_frequency"],
        recurrence_end_date=data["recurrence_end_date"],
        source_expense_id=None,
        last_generated_date=data["last_generated_date"],
    )
    db.session.add(expense)
    db.session.commit()

    flash("Transaction added.", "success")
    return redirect(url_for("index"))


@app.route("/delete/<int:expense_id>")
@login_required
def delete(expense_id):
    user = get_current_user()
    if not user:
        return redirect(url_for("login"))

    expense = Expense.query.filter_by(id=expense_id, user_id=user.id).first()
    if not expense:
        flash("Transaction not found.", "error")
        return redirect(url_for("index"))

    if expense.is_recurring and expense.source_expense_id is None:
        Expense.query.filter_by(user_id=user.id, source_expense_id=expense.id).delete()

    db.session.delete(expense)
    db.session.commit()

    flash("Transaction deleted.", "success")
    return redirect(url_for("index"))


@app.route("/update/<int:expense_id>", methods=["GET", "POST"])
@login_required
def update_expense(expense_id):
    user = get_current_user()
    if not user:
        return redirect(url_for("login"))

    expense = Expense.query.filter_by(id=expense_id, user_id=user.id).first()
    if not expense:
        flash("Transaction not found.", "error")
        return redirect(url_for("index"))

    if flask_request.method == "POST":
        try:
            data = parse_transaction_form(flask_request.form, RECURRENCE_FREQUENCIES)
        except ValueError as error:
            flash(str(error), "error")
            return render_template("update.html", expense=expense)

        expense.title = data["title"]
        expense.amount = data["amount"]
        expense.type = data["type"]
        expense.category = data["category"]
        expense.date = data["date"]
        expense.is_recurring = data["is_recurring"]
        expense.recurrence_frequency = data["recurrence_frequency"]
        expense.recurrence_end_date = data["recurrence_end_date"]
        expense.last_generated_date = data["last_generated_date"]

        if expense.source_expense_id is not None and expense.is_recurring:
            expense.source_expense_id = None

        db.session.commit()
        flash("Transaction updated.", "success")
        return redirect(url_for("index"))

    return render_template("update.html", expense=expense)


@app.route("/export/csv")
@login_required
def export_csv():
    user = get_current_user()
    if not user:
        return redirect(url_for("login"))

    materialize_recurring_transactions(user.id)
    export_data = get_export_data(user.id)

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "Title",
            "Amount",
            "Type",
            "Category",
            "Date",
            "Recurring",
            "Recurrence Frequency",
            "Recurrence End Date",
        ]
    )

    for expense in export_data["expenses"]:
        writer.writerow(
            [
                expense.title,
                expense.amount,
                expense.type,
                expense.category,
                expense.date.strftime("%Y-%m-%d"),
                "Yes" if expense.is_recurring else "No",
                expense.recurrence_frequency or "",
                expense.recurrence_end_date.strftime("%Y-%m-%d") if expense.recurrence_end_date else "",
            ]
        )

    response = Response(output.getvalue(), mimetype="text/csv")
    response.headers["Content-Disposition"] = f"attachment; filename={get_export_filename('csv', export_data['selected_month'])}"
    return response


@app.route("/export/excel")
@login_required
def export_excel():
    try:
        from openpyxl import Workbook
    except ImportError:
        flash("Excel export requires openpyxl in your Python environment.", "error")
        return redirect_to_dashboard()

    user = get_current_user()
    if not user:
        return redirect(url_for("login"))

    materialize_recurring_transactions(user.id)
    export_data = get_export_data(user.id)

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Transactions"
    sheet.append(
        [
            "Title",
            "Amount",
            "Type",
            "Category",
            "Date",
            "Recurring",
            "Recurrence Frequency",
            "Recurrence End Date",
        ]
    )

    for expense in export_data["expenses"]:
        sheet.append(
            [
                expense.title,
                expense.amount,
                expense.type,
                expense.category,
                expense.date.strftime("%Y-%m-%d"),
                "Yes" if expense.is_recurring else "No",
                expense.recurrence_frequency or "",
                expense.recurrence_end_date.strftime("%Y-%m-%d") if expense.recurrence_end_date else "",
            ]
        )

    for column_cells in sheet.columns:
        width = max(len(str(cell.value or "")) for cell in column_cells) + 2
        sheet.column_dimensions[column_cells[0].column_letter].width = min(width, 30)

    output = io.BytesIO()
    workbook.save(output)
    output.seek(0)

    response = Response(
        output.getvalue(),
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response.headers["Content-Disposition"] = f"attachment; filename={get_export_filename('xlsx', export_data['selected_month'])}"
    return response


@app.route("/export/pdf")
@login_required
def export_pdf():
    try:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4, landscape
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    except ImportError:
        flash("PDF export requires reportlab in your Python environment.", "error")
        return redirect_to_dashboard()

    user = get_current_user()
    if not user:
        return redirect(url_for("login"))

    materialize_recurring_transactions(user.id)
    export_data = get_export_data(user.id)

    output = io.BytesIO()
    document = SimpleDocTemplate(output, pagesize=landscape(A4))
    styles = getSampleStyleSheet()

    table_data = [["Title", "Amount", "Type", "Category", "Date", "Recurring", "Frequency", "End Date"]]

    for expense in export_data["expenses"]:
        table_data.append(
            [
                expense.title,
                f"Rs. {expense.amount:.2f}",
                expense.type,
                expense.category,
                expense.date.strftime("%Y-%m-%d"),
                "Yes" if expense.is_recurring else "No",
                expense.recurrence_frequency or "",
                expense.recurrence_end_date.strftime("%Y-%m-%d") if expense.recurrence_end_date else "",
            ]
        )

    elements = [
        Paragraph("Expense Tracker Export", styles["Title"]),
        Spacer(1, 12),
        Paragraph(f"Month: {export_data['selected_month']}", styles["Normal"]),
        Spacer(1, 12),
    ]

    table = Table(table_data, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2f5d6a")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f3f6f8")]),
            ]
        )
    )
    elements.append(table)
    document.build(elements)
    output.seek(0)

    response = Response(output.getvalue(), mimetype="application/pdf")
    response.headers["Content-Disposition"] = f"attachment; filename={get_export_filename('pdf', export_data['selected_month'])}"
    return response


with app.app_context():
    ensure_schema()


if __name__ == "__main__":
    app.run(debug=True)
