from flask import Flask, render_template, request, session, redirect, url_for
from functools import wraps
from datetime import datetime, timedelta
import csv
import os
from io import StringIO, BytesIO
from werkzeug.utils import secure_filename
from openpyxl import load_workbook
from database.db import (
    init_db, seed_db, find_user_by_email, create_user, verify_password,
    get_user_by_id, get_user_expenses, get_expense_summary,
    add_expense as db_add_expense, get_expense_by_id,
    update_expense as db_update_expense, delete_expense as db_delete_expense,
    get_user_expenses_filtered, bulk_import_expenses,
    create_admin, find_admin_by_email, verify_admin_password, get_admin_by_id,
    get_all_users, get_all_expenses, delete_user,
    log_activity, get_activity_logs, get_user_activity,
    get_system_stats, get_expense_stats_by_category, get_expense_trend, get_db
)

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'spendly-secret-key-change-in-production')
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size

ALLOWED_EXTENSIONS = {'csv', 'xlsx', 'xls'}

# Paytm to Spendly category mapping
PAYTM_CATEGORY_MAP = {
    'Payment': 'Transport',
    'Bill Payment': 'Bills',
    'Recharge': 'Bills',
    'Flight Booking': 'Transport',
    'Bus Booking': 'Transport',
    'Hotel Booking': 'Transport',
    'Food': 'Food',
    'Grocery': 'Food',
    'Restaurant': 'Food',
    'Movie': 'Health',
    'Insurance': 'Bills',
    'Medical': 'Health',
    'Health': 'Health',
    'Shopping': 'Food',
    'Transfer': 'Transport',
    'Mobile Recharge': 'Bills',
    'DTH Recharge': 'Bills'
}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# Initialize database on startup
init_db()
seed_db()


# ------------------------------------------------------------------ #
# Decorators                                                          #
# ------------------------------------------------------------------ #

def login_required(f):
    """Decorator to require user to be logged in."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function


def admin_required(f):
    """Decorator to require admin to be logged in."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'admin_id' not in session:
            return redirect(url_for('admin_login'))
        return f(*args, **kwargs)
    return decorated_function


# ------------------------------------------------------------------ #
# Routes                                                              #
# ------------------------------------------------------------------ #

@app.route("/")
def landing():
    # Check if user is logged in
    if 'user_id' in session:
        user_id = session['user_id']
        user = get_user_by_id(user_id)

        # Get user's expense stats
        expenses = get_user_expenses(user_id)
        summary = {}

        for expense in expenses:
            cat = expense['category']
            summary[cat] = summary.get(cat, 0) + expense['amount']

        total_spent = sum(summary.values()) if summary else 0
        expense_count = len(expenses)

        return render_template('landing.html',
                             logged_in=True,
                             user=user,
                             total_spent=total_spent,
                             summary=summary,
                             expense_count=expense_count)

    # Not logged in - show demo data
    return render_template('landing.html',
                         logged_in=False,
                         total_spent=11750.00,
                         summary={'Bills': 4500, 'Food': 3200, 'Health': 2050, 'Transport': 1800},
                         expense_count=8)


@app.route("/register", methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')

        # Validate input
        error = None
        if not name:
            error = 'Name is required.'
        elif not email:
            error = 'Email is required.'
        elif not password:
            error = 'Password is required.'
        elif len(password) < 8:
            error = 'Password must be at least 8 characters.'

        if error is None:
            # Try to create user
            user_id = create_user(name, email, password)
            if user_id is None:
                error = 'Email already registered. Please sign in instead.'
            else:
                # Registration successful, log them in and log activity
                session['user_id'] = user_id
                log_activity(user_id, 'registered', f'User registered with email: {email}')
                return redirect(url_for('profile'))

        return render_template('register.html', error=error)

    return render_template('register.html')


@app.route("/login", methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')

        error = None
        user = find_user_by_email(email)

        if user is None:
            error = 'Email not found.'
        elif not verify_password(user['password_hash'], password):
            error = 'Incorrect password.'

        if error is None:
            # Login successful
            session['user_id'] = user['id']
            log_activity(user['id'], 'login', f'User logged in from IP')
            return redirect(url_for('profile'))

        return render_template('login.html', error=error)

    return render_template('login.html')


# ------------------------------------------------------------------ #
# Placeholder routes — students will implement these                  #
# ------------------------------------------------------------------ #

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for('landing'))


@app.route("/profile")
@login_required
def profile():
    user_id = session['user_id']
    user = get_user_by_id(user_id)

    # Get filter parameters from query string
    category = request.args.get('category', '').strip() or None
    date_range = request.args.get('date_range', 'all').strip()
    start_date = None
    end_date = None

    # Validate category
    valid_categories = ['Bills', 'Food', 'Health', 'Transport']
    if category and category not in valid_categories:
        category = None

    # Calculate date based on date range
    if date_range == 'this_month':
        today = datetime.now().date()
        start_date = today.replace(day=1)
        end_date = today
    elif date_range == 'last_3_months':
        today = datetime.now().date()
        end_date = today
        start_date = end_date - timedelta(days=90)
    elif date_range == 'custom':
        custom_start = request.args.get('start_date', '').strip()
        custom_end = request.args.get('end_date', '').strip()

        # Validate custom dates
        if custom_start:
            try:
                start_date = datetime.strptime(custom_start, '%Y-%m-%d').date()
            except ValueError:
                start_date = None

        if custom_end:
            try:
                end_date = datetime.strptime(custom_end, '%Y-%m-%d').date()
            except ValueError:
                end_date = None

    # Get filtered expenses
    expenses = get_user_expenses_filtered(user_id, category=category,
                                         start_date=start_date, end_date=end_date)

    # Calculate summary from filtered expenses
    summary = {}
    for expense in expenses:
        cat = expense['category']
        summary[cat] = summary.get(cat, 0) + expense['amount']

    total_spent = sum(summary.values()) if summary else 0

    return render_template('profile.html',
                         user=user,
                         expenses=expenses,
                         summary=summary,
                         total_spent=total_spent,
                         filter_category=category,
                         filter_date_range=date_range,
                         filter_start_date=request.args.get('start_date', ''),
                         filter_end_date=request.args.get('end_date', ''))


@app.route("/expenses/add", methods=['GET', 'POST'])
@login_required
def add_expense():
    if request.method == 'POST':
        user_id = session['user_id']
        amount = request.form.get('amount', '').strip()
        category = request.form.get('category', '').strip()
        description = request.form.get('description', '').strip()
        date = request.form.get('date', '').strip()

        error = None

        # Validate amount
        if not amount:
            error = 'Amount is required.'
        else:
            try:
                amount = float(amount)
                if amount <= 0:
                    error = 'Amount must be a positive number.'
            except ValueError:
                error = 'Amount must be a valid number.'

        # Validate category
        if error is None:
            valid_categories = ['Bills', 'Food', 'Health', 'Transport']
            if category not in valid_categories:
                error = 'Please select a valid category.'

        # Validate description
        if error is None and description and len(description) > 255:
            error = 'Description is too long (max 255 characters).'

        # Validate date
        if error is None:
            if not date:
                error = 'Date is required.'
            else:
                try:
                    expense_date = datetime.strptime(date, '%Y-%m-%d')
                    if expense_date.date() > datetime.now().date():
                        error = 'Expense date cannot be in the future.'
                except ValueError:
                    error = 'Please enter a valid date.'

        if error is None:
            expense_id = db_add_expense(user_id, amount, category, description, date)
            if expense_id:
                log_activity(user_id, 'expense_added', f'Added {category} expense of {amount}')
                return redirect(url_for('profile'))
            else:
                error = 'Failed to save expense. Please try again.'

        return render_template('add_expense.html', error=error,
                             amount=amount, category=category,
                             description=description, date=date)

    # GET request - show form
    today = datetime.now().strftime('%Y-%m-%d')
    return render_template('add_expense.html', today=today)


@app.route("/expenses/<int:id>/edit", methods=['GET', 'POST'])
@login_required
def edit_expense(id):
    user_id = session['user_id']
    expense = get_expense_by_id(id, user_id)

    if not expense:
        return redirect(url_for('profile'))

    if request.method == 'POST':
        amount = request.form.get('amount', '').strip()
        category = request.form.get('category', '').strip()
        description = request.form.get('description', '').strip()
        date = request.form.get('date', '').strip()

        error = None

        # Validate amount
        if not amount:
            error = 'Amount is required.'
        else:
            try:
                amount = float(amount)
                if amount <= 0:
                    error = 'Amount must be a positive number.'
            except ValueError:
                error = 'Amount must be a valid number.'

        # Validate category
        if error is None:
            valid_categories = ['Bills', 'Food', 'Health', 'Transport']
            if category not in valid_categories:
                error = 'Please select a valid category.'

        # Validate description
        if error is None and description and len(description) > 255:
            error = 'Description is too long (max 255 characters).'

        # Validate date
        if error is None:
            if not date:
                error = 'Date is required.'
            else:
                try:
                    expense_date = datetime.strptime(date, '%Y-%m-%d')
                    if expense_date.date() > datetime.now().date():
                        error = 'Expense date cannot be in the future.'
                except ValueError:
                    error = 'Please enter a valid date.'

        if error is None:
            success = db_update_expense(id, user_id, amount, category, description, date)
            if success:
                log_activity(user_id, 'expense_updated', f'Updated expense #{id}')
                return redirect(url_for('profile'))
            else:
                error = 'Failed to update expense. Please try again.'

        return render_template('edit_expense.html', error=error, expense_id=id,
                             amount=amount, category=category,
                             description=description, date=date)

    # GET request - show form with existing data
    return render_template('edit_expense.html', expense=expense)


@app.route("/expenses/<int:id>/delete", methods=['POST'])
@login_required
def delete_expense(id):
    user_id = session['user_id']
    success = db_delete_expense(id, user_id)
    if success:
        log_activity(user_id, 'expense_deleted', f'Deleted expense #{id}')
    return redirect(url_for('profile'))


@app.route("/import", methods=['GET', 'POST'])
@login_required
def import_expenses():
    if request.method == 'POST':
        user_id = session['user_id']

        # Check if file is present
        if 'file' not in request.files:
            error = 'No file selected. Please upload a CSV or Excel file.'
            return render_template('import.html', error=error)

        file = request.files['file']
        if file.filename == '':
            error = 'No file selected. Please upload a CSV or Excel file.'
            return render_template('import.html', error=error)

        if not allowed_file(file.filename):
            error = 'Invalid file type. Please upload a CSV or Excel file (.csv, .xlsx, .xls).'
            return render_template('import.html', error=error)

        try:
            # Read file content
            if file.filename.endswith('.csv'):
                stream = StringIO(file.stream.read().decode('utf-8', errors='replace'))
                csv_reader = csv.DictReader(stream)
                rows = list(csv_reader)
            elif file.filename.endswith(('.xlsx', '.xls')):
                # Read Excel file
                try:
                    excel_file = BytesIO(file.stream.read())
                    workbook = load_workbook(excel_file)

                    # Try to find the Passbook or History sheet
                    worksheet = None
                    sheet_names = [sheet.lower() for sheet in workbook.sheetnames]

                    if any('passbook' in name or 'history' in name for name in sheet_names):
                        for name in workbook.sheetnames:
                            if 'passbook' in name.lower() or 'history' in name.lower():
                                worksheet = workbook[name]
                                break

                    # If not found, use active sheet
                    if worksheet is None:
                        worksheet = workbook.active

                    # Extract headers from first row (case-insensitive)
                    headers = [str(cell.value).strip() if cell.value else '' for cell in worksheet[1]]

                    # Extract data rows
                    rows = []
                    for row in worksheet.iter_rows(min_row=2, values_only=False):
                        row_dict = {}
                        for idx, header in enumerate(headers):
                            cell = row[idx]
                            value = cell.value if cell else ''
                            if value and header:  # Only add non-empty headers
                                row_dict[header] = value
                        if row_dict:  # Only add non-empty rows
                            rows.append(row_dict)

                except Exception as e:
                    error = f'Failed to read Excel file: {str(e)}'
                    return render_template('import.html', error=error)
            else:
                error = 'Invalid file type. Please upload a CSV or Excel file (.csv, .xlsx, .xls).'
                return render_template('import.html', error=error)

            if not rows:
                error = 'File is empty. Please check your file and try again.'
                return render_template('import.html', error=error)

            # Parse expenses from CSV
            expenses_to_import = []
            parsing_errors = []

            for i, row in enumerate(rows, start=2):
                try:
                    # Make column lookup case-insensitive and handle variations
                    row_lower = {k.lower().strip(): v for k, v in row.items()}

                    # Try to find columns with flexible names
                    date_str = None
                    description = None
                    amount_str = None
                    trans_type = None
                    status = None

                    # Find date column
                    for key in row_lower:
                        if 'date' in key:
                            date_str = str(row_lower[key]).strip()
                            break

                    # Find description column
                    for key in row_lower:
                        if 'desc' in key or 'narration' in key or 'remark' in key:
                            description = str(row_lower[key]).strip()
                            break

                    # Find amount column
                    for key in row_lower:
                        if 'amount' in key or 'value' in key:
                            amount_str = str(row_lower[key]).strip()
                            break

                    # Find transaction type
                    for key in row_lower:
                        if 'type' in key or 'txn' in key:
                            trans_type = str(row_lower[key]).strip().lower()
                            break

                    # Find status
                    for key in row_lower:
                        if 'status' in key or 'state' in key:
                            status = str(row_lower[key]).strip().upper()
                            break

                    # Skip if critical fields missing
                    if not date_str or not amount_str:
                        continue

                    # Skip if status is not completed (be flexible with status values)
                    if status and status not in ['COMPLETED', 'SUCCESS', 'DONE']:
                        continue

                    # Skip if no description
                    if not description:
                        description = 'Paytm Transaction'

                    # Parse amount (remove currency symbols and commas)
                    try:
                        amount = float(amount_str.replace('₹', '').replace(',', '').replace('₹', '').strip())
                    except ValueError:
                        parsing_errors.append(f"Row {i}: Invalid amount: {amount_str}")
                        continue

                    # Only import debits/expenses (be flexible with type values)
                    if trans_type:
                        if trans_type not in ['debit', 'withdrawal', 'payment', 'paid', 'pending-debit']:
                            continue

                    if amount <= 0:
                        continue

                    # Parse date (try multiple formats)
                    date_obj = None
                    for date_format in ['%d/%m/%Y', '%Y-%m-%d', '%d-%m-%Y', '%m/%d/%Y']:
                        try:
                            date_obj = datetime.strptime(date_str, date_format)
                            break
                        except ValueError:
                            continue

                    if not date_obj:
                        parsing_errors.append(f"Row {i}: Invalid date format: {date_str}")
                        continue

                    # Map category based on description
                    category = 'Food'  # Default
                    for keyword, cat in PAYTM_CATEGORY_MAP.items():
                        if keyword.lower() in description.lower():
                            category = cat
                            break

                    expenses_to_import.append({
                        'amount': amount,
                        'category': category,
                        'description': description,
                        'date': date_obj.strftime('%Y-%m-%d')
                    })

                except Exception as e:
                    parsing_errors.append(f"Row {i}: {str(e)}")

            if not expenses_to_import:
                error = 'No valid expenses found. Please check your file format.'
                if parsing_errors:
                    error += '\n\nParsing issues:\n' + '\n'.join(parsing_errors[:5])
                else:
                    # No parsing errors means all rows were skipped - likely format issue
                    if rows:
                        found_cols = list(rows[0].keys())
                        error += f'\n\nColumns found: {", ".join(found_cols)}\n\n'
                        error += 'Expected columns: Date, Description/Narration, Amount, Type, Status\n'
                        error += 'Status must be: COMPLETED, SUCCESS, or DONE\n'
                        error += 'Type must contain: debit, payment, or withdrawal'
                return render_template('import.html', error=error)

            # Bulk import expenses
            result = bulk_import_expenses(user_id, expenses_to_import)

            # Log the import action
            log_activity(user_id, 'expenses_imported',
                        f'Imported {result["success"]} expenses from file')

            # Prepare summary message
            summary = f"✓ Imported {result['success']} expenses"
            if result['duplicates'] > 0:
                summary += f", skipped {result['duplicates']} duplicates"
            if result['failed'] > 0:
                summary += f", {result['failed']} failed to import"

            return render_template('import.html',
                                 success=True,
                                 summary=summary,
                                 imported=result['success'],
                                 duplicates=result['duplicates'],
                                 failed=result['failed'])

        except Exception as e:
            error = f'Error processing file: {str(e)}'
            return render_template('import.html', error=error)

    # GET request - show import form
    return render_template('import.html')


# ================================================================ #
# ADMIN ROUTES                                                     #
# ================================================================ #

@app.route("/admin/register", methods=['GET', 'POST'])
def admin_register():
    """Register the first admin account."""
    # Check if any admin already exists
    try:
        db = get_db()
        cursor = db.cursor()
        cursor.execute('SELECT COUNT(*) as count FROM admins')
        admin_count = cursor.fetchone()['count']
        db.close()

        if admin_count > 0:
            return redirect(url_for('admin_login'))
    except Exception:
        pass  # If there's an error, continue with registration

    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')

        error = None
        if not email:
            error = 'Email is required.'
        elif not password:
            error = 'Password is required.'
        elif len(password) < 8:
            error = 'Password must be at least 8 characters.'

        if error is None:
            admin_id = create_admin(email, password)
            if admin_id:
                session['admin_id'] = admin_id
                return redirect(url_for('admin_dashboard'))
            else:
                error = 'Admin with this email already exists.'

        return render_template('admin/register.html', error=error)

    return render_template('admin/register.html')


@app.route("/admin/login", methods=['GET', 'POST'])
def admin_login():
    """Admin login page."""
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')

        error = None
        admin = find_admin_by_email(email)

        if admin is None:
            error = 'Admin email not found.'
        elif not verify_admin_password(admin['password_hash'], password):
            error = 'Incorrect password.'

        if error is None:
            session['admin_id'] = admin['id']
            return redirect(url_for('admin_dashboard'))

        return render_template('admin/login.html', error=error)

    return render_template('admin/login.html')


@app.route("/admin/logout")
def admin_logout():
    """Logout admin and clear session."""
    session.clear()
    return redirect(url_for('landing'))


@app.route("/admin")
@admin_required
def admin_dashboard():
    """Admin dashboard with system statistics."""
    stats = get_system_stats()
    category_stats = get_expense_stats_by_category()
    recent_activity = get_activity_logs(limit=10)

    return render_template('admin/dashboard.html',
                         stats=stats,
                         category_stats=category_stats,
                         recent_activity=recent_activity)


@app.route("/admin/users")
@admin_required
def admin_users():
    """List all users."""
    search = request.args.get('search', '').strip()
    users = get_all_users()

    # Filter users if search term provided
    if search:
        users = [u for u in users if search.lower() in u['name'].lower() or search.lower() in u['email'].lower()]

    return render_template('admin/users.html', users=users, search=search)


@app.route("/admin/users/<int:user_id>")
@admin_required
def admin_user_detail(user_id):
    """View user details and activity."""
    user = get_user_by_id(user_id)
    if not user:
        return redirect(url_for('admin_users'))

    expenses = get_user_expenses(user_id)
    activity = get_user_activity(user_id, limit=20)
    summary = get_expense_summary(user_id)

    return render_template('admin/user_detail.html',
                         user=user,
                         expenses=expenses,
                         activity=activity,
                         summary=summary)


@app.route("/admin/users/<int:user_id>/edit", methods=['POST'])
@admin_required
def admin_edit_user(user_id):
    """Edit user information."""
    user = get_user_by_id(user_id)
    if not user:
        return redirect(url_for('admin_users'))

    name = request.form.get('name', '').strip()
    error = None

    if not name:
        error = 'Name is required.'

    if not error:
        # Update user in database
        db = get_db()
        cursor = db.cursor()
        cursor.execute('UPDATE users SET name = ? WHERE id = ?', (name, user_id))
        db.commit()
        db.close()

    return redirect(url_for('admin_user_detail', user_id=user_id))


@app.route("/admin/users/<int:user_id>/delete", methods=['POST'])
@admin_required
def admin_delete_user(user_id):
    """Delete a user and all their data."""
    user = get_user_by_id(user_id)
    if user:
        delete_user(user_id)

    return redirect(url_for('admin_users'))


@app.route("/admin/expenses")
@admin_required
def admin_expenses():
    """View all expenses with filtering."""
    category = request.args.get('category', '').strip() or None
    expenses = get_all_expenses()

    # Filter by category if provided
    if category:
        valid_categories = ['Bills', 'Food', 'Health', 'Transport']
        if category in valid_categories:
            expenses = [e for e in expenses if e['category'] == category]
        else:
            category = None

    return render_template('admin/expenses.html',
                         expenses=expenses,
                         filter_category=category)


@app.route("/admin/expenses/<int:id>/delete", methods=['POST'])
@admin_required
def admin_delete_expense(id):
    """Delete an expense."""
    db = get_db()
    cursor = db.cursor()
    cursor.execute('DELETE FROM expenses WHERE id = ?', (id,))
    db.commit()
    db.close()

    return redirect(url_for('admin_expenses'))


@app.route("/admin/activity")
@admin_required
def admin_activity():
    """View activity logs."""
    page = request.args.get('page', 1, type=int)
    limit = 50
    offset = (page - 1) * limit

    activity = get_activity_logs(limit=limit + 1)
    has_next = len(activity) > limit
    if has_next:
        activity = activity[:limit]

    return render_template('admin/activity.html',
                         activity=activity,
                         page=page,
                         has_next=has_next)


@app.route("/admin/export")
@admin_required
def admin_export():
    """Export data as CSV."""
    format_type = request.args.get('format', 'csv')

    if format_type == 'csv':
        # Get all data
        users = get_all_users()
        expenses = get_all_expenses()

        # Create CSV content
        output = StringIO()
        writer = csv.writer(output)

        # Write users section
        writer.writerow(['USERS'])
        writer.writerow(['ID', 'Name', 'Email', 'Created At', 'Expense Count'])
        for user in users:
            writer.writerow([
                user['id'],
                user['name'],
                user['email'],
                user['created_at'],
                user['expense_count']
            ])

        writer.writerow([])
        writer.writerow(['EXPENSES'])
        writer.writerow(['ID', 'User', 'Email', 'Amount', 'Category', 'Description', 'Date'])
        for expense in expenses:
            writer.writerow([
                expense['id'],
                expense['user_name'],
                expense['user_email'],
                expense['amount'],
                expense['category'],
                expense['description'],
                expense['date']
            ])

        response_content = output.getvalue()
        return response_content, 200, {
            'Content-Type': 'text/csv',
            'Content-Disposition': 'attachment; filename=expense-tracker-export.csv'
        }

    return render_template('admin/export.html')


if __name__ == "__main__":
    port = int(os.environ.get('PORT', 5001))
    debug = os.environ.get('FLASK_ENV') == 'development'
    app.run(debug=debug, port=port)
