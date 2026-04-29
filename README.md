# Expense Tracker Lite

A full-stack web application to manage personal finances by tracking income and expenses, setting budget limits, and exporting financial reports.
The application provides user authentication, monthly summaries, and data visualization to help users monitor their spending habits effectively.

---

## Features

### User Management

* User registration and login system
* Secure authentication
* Forgot password functionality
* User profile update

### Expense Management

* Add income and expense transactions
* Update and delete transactions
* Automatic balance calculation
* Monthly income and expense summary
* Budget limit setting and validation

### Data Visualization

* Category-wise pie chart visualization
* Monthly financial summary dashboard

### Export & Reports

* Export transactions to:

  * CSV
  * Excel
  * PDF

### UI & Storage

* Responsive user interface
* Persistent data storage using database
* Organized folder structure using templates and static files

---

## Technologies Used

### Frontend

* HTML5
* CSS3
* JavaScript

### Backend

* Python
* Flask

### Database

* SQLite

### Libraries / Tools

* Chart.js
* Pandas (for Excel export)
* ReportLab / FPDF (for PDF generation)

---

## Project Structure

```
expense_tracker_lite/
│
├── app.py
├── request.py
├── instance/
│   └── expense.db
│
├── static/
│   ├── style.css
│   └── script.js
│
├── templates/
│   ├── index.html
│   ├── login.html
│   ├── signup.html
│   └── update.html
│
├── .gitignore
└── README.md
```

---

## Key Functionalities Implemented

* Budget limit tracking system
* Monthly income and expense calculations
* Export reports in multiple formats (CSV, Excel, PDF)
* Authentication and session management
* Dynamic dashboard updates
* Structured backend using Flask routes

---

## Future Improvements

* Monthly expense bar chart visualization
* Dark mode UI
* Email notifications for budget alerts
* Data backup and restore feature
* Deployment on cloud (Render / Railway / AWS)

---

## How to Run the Project

1. Clone the repository

```
git clone https://github.com/NIDHI-2007/Expense_tracker_lite.git
```

2. Navigate to the project folder

```
cd Expense_tracker_lite
```

3. Install dependencies

```
pip install -r requirements.txt
```

4. Run the application

```
python app.py
```

5. Open in browser

```
http://127.0.0.1:5000
```

---

## Author

**Nidhi Deshpande**
