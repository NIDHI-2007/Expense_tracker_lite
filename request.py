from datetime import datetime


def parse_month(raw_value):
    if raw_value:
        try:
            parsed = datetime.strptime(raw_value, "%Y-%m")
            return raw_value, parsed.year, parsed.month
        except ValueError:
            pass

    now = datetime.now()
    return now.strftime("%Y-%m"), now.year, now.month


def get_selected_category(form, transaction_type):
    categories = [item.strip() for item in form.getlist("category") if item.strip()]

    if not categories:
        raise ValueError("Category is required.")

    if len(categories) == 1:
        return categories[0]

    if transaction_type == "income":
        return categories[-1]

    return categories[0]


def parse_transaction_form(form, recurrence_frequencies):
    title = form.get("title", "").strip()
    amount_text = form.get("amount", "").strip()
    transaction_type = form.get("type", "").strip().lower()
    date_text = form.get("date", "").strip()

    if not title:
        raise ValueError("Title is required.")

    if transaction_type not in {"income", "expense"}:
        raise ValueError("Transaction type must be income or expense.")

    try:
        amount = float(amount_text)
    except ValueError:
        raise ValueError("Amount must be a valid number.")

    if amount <= 0:
        raise ValueError("Amount must be greater than zero.")

    try:
        transaction_date = datetime.strptime(date_text, "%Y-%m-%d").date()
    except ValueError:
        raise ValueError("Date must be in YYYY-MM-DD format.")

    is_recurring = form.get("is_recurring") in {"1", "true", "on", "yes"}
    recurrence_frequency = None
    recurrence_end_date = None
    last_generated_date = None

    if is_recurring:
        recurrence_frequency = form.get("recurrence_frequency", "").strip().lower()
        recurrence_end_text = form.get("recurrence_end_date", "").strip()

        if recurrence_frequency not in recurrence_frequencies:
            raise ValueError("Choose a recurring frequency.")

        if recurrence_end_text:
            try:
                recurrence_end_date = datetime.strptime(recurrence_end_text, "%Y-%m-%d").date()
            except ValueError:
                raise ValueError("Recurring end date must be in YYYY-MM-DD format.")

            if recurrence_end_date < transaction_date:
                raise ValueError("Recurring end date must be on or after the transaction date.")

        last_generated_date = transaction_date

    return {
        "title": title,
        "amount": amount,
        "type": transaction_type,
        "category": get_selected_category(form, transaction_type),
        "date": transaction_date,
        "is_recurring": is_recurring,
        "recurrence_frequency": recurrence_frequency,
        "recurrence_end_date": recurrence_end_date,
        "last_generated_date": last_generated_date,
    }
