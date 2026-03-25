# Spendly - Expense Tracker

A Flask-based web application for tracking and managing personal expenses.

## Features

- **User Authentication**: Register and login with email/password
- **Expense Management**: Add, edit, and delete expenses
- **Category Filtering**: Filter expenses by category (Bills, Food, Health, Transport)
- **Date Range Filtering**: View expenses by custom date ranges
- **Import Expenses**: Bulk import expenses from Paytm/bank statements (CSV/Excel)
- **Expense Summary**: View spending breakdown by category

## Local Development

### Prerequisites
- Python 3.11+
- pip

### Setup

1. Clone the repository:
```bash
git clone https://github.com/kingkoo13/expense-tracker.git
cd expense-tracker
```

2. Create virtual environment:
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

4. Run the application:
```bash
python app.py
```

The app will be available at `http://localhost:5001`

### Test Users

- Email: `nitish@example.com` | Password: `password123`
- Email: `priya@example.com` | Password: `password456`

## Deployment on Render

### Steps to Deploy

1. **Create .env file on Render**:
   - Go to your Render service dashboard
   - Navigate to "Environment" tab
   - Add these variables:
     ```
     FLASK_ENV=production
     SECRET_KEY=<generate-a-random-secret-key>
     ```
   - To generate SECRET_KEY, run: `python -c "import secrets; print(secrets.token_hex(32))"`

2. **Connect GitHub Repository**:
   - Your GitHub account should already be connected to Render
   - The deployment will automatically trigger on pushes to main

3. **Verify Deployment**:
   - Check the Render dashboard for deployment logs
   - Visit your app URL to confirm it's running

## Technologies

- **Backend**: Flask 3.1.3
- **Database**: SQLite
- **Server**: Gunicorn (production)
- **Frontend**: HTML5, CSS3, Vanilla JavaScript
- **Excel Parsing**: openpyxl

## Project Structure

```
.
├── app.py                 # Main Flask application
├── database/
│   ├── __init__.py
│   └── db.py             # Database initialization and queries
├── static/
│   ├── css/
│   │   └── style.css     # Styling
│   └── js/
│       └── main.js       # Frontend JavaScript
├── templates/            # HTML templates
├── requirements.txt      # Python dependencies
├── Procfile             # Render deployment config
├── runtime.txt          # Python version
└── .env.example         # Example environment variables
```

## License

MIT
