import sqlite3
import os
from werkzeug.security import generate_password_hash, check_password_hash


def get_db():
    """
    Get a database connection to the SQLite database.

    Returns a connection with:
    - Foreign keys enabled
    - Row factory set to sqlite3.Row for dict-like access
    - check_same_thread disabled for Flask compatibility
    """
    db_path = os.path.join(
        os.path.dirname(os.path.dirname(__file__)),
        'instance',
        'spendly.db'
    )

    # Ensure instance directory exists
    os.makedirs(os.path.dirname(db_path), exist_ok=True)

    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys = ON')

    return conn


def init_db():
    """
    Initialize the database by creating all tables.

    Tables created:
    - users: stores user accounts with email and hashed passwords
    - expenses: stores expense records linked to users
    - admins: stores admin accounts with email and hashed passwords
    - activity_logs: tracks user actions for audit trail
    """
    db = get_db()
    cursor = db.cursor()

    # Create users table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # Create expenses table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            amount REAL NOT NULL,
            category TEXT NOT NULL,
            description TEXT,
            date DATE NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    ''')

    # Create admins table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS admins (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    # Create activity_logs table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS activity_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            action TEXT NOT NULL,
            details TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    ''')

    db.commit()
    db.close()


def seed_db():
    """
    Seed the database with sample data for development.

    Creates 2 test users and several expense records for testing.
    """
    db = get_db()
    cursor = db.cursor()

    try:
        # Create test users
        users = [
            {
                'name': 'Nitish Kumar',
                'email': 'nitish@example.com',
                'password': 'password123'
            },
            {
                'name': 'Priya Singh',
                'email': 'priya@example.com',
                'password': 'password456'
            }
        ]

        user_ids = []
        for user in users:
            cursor.execute('''
                INSERT INTO users (name, email, password_hash)
                VALUES (?, ?, ?)
            ''', (
                user['name'],
                user['email'],
                generate_password_hash(user['password'])
            ))
            user_ids.append(cursor.lastrowid)

        # Create sample expenses for the first user
        expenses = [
            {
                'user_id': user_ids[0],
                'amount': 4500.00,
                'category': 'Bills',
                'description': 'Monthly electricity and water bill',
                'date': '2026-03-20'
            },
            {
                'user_id': user_ids[0],
                'amount': 800.00,
                'category': 'Food',
                'description': 'Grocery shopping at local market',
                'date': '2026-03-21'
            },
            {
                'user_id': user_ids[0],
                'amount': 2200.00,
                'category': 'Food',
                'description': 'Restaurant dinner with friends',
                'date': '2026-03-22'
            },
            {
                'user_id': user_ids[0],
                'amount': 1500.00,
                'category': 'Health',
                'description': 'Doctor visit and medicines',
                'date': '2026-03-19'
            },
            {
                'user_id': user_ids[0],
                'amount': 550.00,
                'category': 'Health',
                'description': 'Gym membership renewal',
                'date': '2026-03-23'
            },
            {
                'user_id': user_ids[0],
                'amount': 1800.00,
                'category': 'Transport',
                'description': 'Taxi rides and fuel',
                'date': '2026-03-24'
            },
            {
                'user_id': user_ids[1],
                'amount': 3200.00,
                'category': 'Bills',
                'description': 'Internet and mobile bill',
                'date': '2026-03-23'
            },
            {
                'user_id': user_ids[1],
                'amount': 1200.00,
                'category': 'Food',
                'description': 'Office lunch expenses',
                'date': '2026-03-24'
            }
        ]

        for expense in expenses:
            cursor.execute('''
                INSERT INTO expenses (user_id, amount, category, description, date)
                VALUES (?, ?, ?, ?, ?)
            ''', (
                expense['user_id'],
                expense['amount'],
                expense['category'],
                expense['description'],
                expense['date']
            ))

        db.commit()
        print("✓ Database seeded with sample data")

    except sqlite3.IntegrityError:
        # Data already exists, skip seeding
        print("✓ Database already seeded, skipping")
    finally:
        db.close()


def find_user_by_email(email):
    """
    Find a user by email address.

    Args:
        email: User email to search for

    Returns:
        User dict (with id, name, email, password_hash) or None if not found
    """
    db = get_db()
    cursor = db.cursor()
    cursor.execute('SELECT * FROM users WHERE email = ?', (email,))
    user = cursor.fetchone()
    db.close()
    return dict(user) if user else None


def create_user(name, email, password):
    """
    Create a new user with hashed password.

    Args:
        name: User's full name
        email: User's email (must be unique)
        password: User's plain text password (will be hashed)

    Returns:
        User ID (int) if success, None if email already exists
    """
    try:
        db = get_db()
        cursor = db.cursor()
        password_hash = generate_password_hash(password)
        cursor.execute('''
            INSERT INTO users (name, email, password_hash)
            VALUES (?, ?, ?)
        ''', (name, email, password_hash))
        db.commit()
        user_id = cursor.lastrowid
        db.close()
        return user_id
    except sqlite3.IntegrityError:
        # Email already exists
        return None


def verify_password(password_hash, password):
    """
    Verify a plain text password against a stored hash.

    Args:
        password_hash: The hash stored in database
        password: Plain text password to verify

    Returns:
        True if password matches, False otherwise
    """
    return check_password_hash(password_hash, password)


def get_user_by_id(user_id):
    """
    Get a user by ID.

    Args:
        user_id: The user's ID

    Returns:
        User dict (with id, name, email, created_at) or None if not found
    """
    db = get_db()
    cursor = db.cursor()
    cursor.execute('SELECT id, name, email, created_at FROM users WHERE id = ?', (user_id,))
    user = cursor.fetchone()
    db.close()
    return dict(user) if user else None


def get_user_expenses(user_id):
    """
    Get all expenses for a user, ordered by date (newest first).

    Args:
        user_id: The user's ID

    Returns:
        List of expense dicts, sorted by date descending
    """
    db = get_db()
    cursor = db.cursor()
    cursor.execute('''
        SELECT id, amount, category, description, date
        FROM expenses
        WHERE user_id = ?
        ORDER BY date DESC
    ''', (user_id,))
    expenses = cursor.fetchall()
    db.close()
    return [dict(expense) for expense in expenses]


def get_user_expenses_filtered(user_id, category=None, start_date=None, end_date=None):
    """
    Get filtered expenses for a user with optional category and date range.

    Args:
        user_id: The user's ID
        category: Optional category filter (Bills, Food, Health, Transport)
        start_date: Optional start date (YYYY-MM-DD format, inclusive)
        end_date: Optional end date (YYYY-MM-DD format, inclusive)

    Returns:
        List of expense dicts, sorted by date descending
    """
    db = get_db()
    cursor = db.cursor()

    # Build query dynamically based on provided filters
    query = '''
        SELECT id, amount, category, description, date
        FROM expenses
        WHERE user_id = ?
    '''
    params = [user_id]

    # Add category filter if provided
    if category:
        query += ' AND category = ?'
        params.append(category)

    # Add start date filter if provided
    if start_date:
        query += ' AND date >= ?'
        params.append(start_date)

    # Add end date filter if provided
    if end_date:
        query += ' AND date <= ?'
        params.append(end_date)

    query += ' ORDER BY date DESC'

    cursor.execute(query, params)
    expenses = cursor.fetchall()
    db.close()
    return [dict(expense) for expense in expenses]


def get_expense_summary(user_id):
    """
    Get expense summary grouped by category for a user.

    Args:
        user_id: The user's ID

    Returns:
        Dict with category → total amount, example: {'Bills': 4500, 'Food': 3000}
    """
    db = get_db()
    cursor = db.cursor()
    cursor.execute('''
        SELECT category, SUM(amount) as total
        FROM expenses
        WHERE user_id = ?
        GROUP BY category
        ORDER BY category
    ''', (user_id,))
    results = cursor.fetchall()
    db.close()
    return {dict(row)['category']: dict(row)['total'] for row in results}


def add_expense(user_id, amount, category, description, date):
    """
    Create a new expense for a user.

    Args:
        user_id: The user's ID
        amount: Expense amount (float) - must be positive
        category: Expense category (Bills, Food, Health, Transport)
        description: Optional description text
        date: Expense date (YYYY-MM-DD format)

    Returns:
        Expense ID (int) on success, None on error
    """
    try:
        db = get_db()
        cursor = db.cursor()
        cursor.execute('''
            INSERT INTO expenses (user_id, amount, category, description, date)
            VALUES (?, ?, ?, ?, ?)
        ''', (user_id, amount, category, description or None, date))
        db.commit()
        expense_id = cursor.lastrowid
        db.close()
        return expense_id
    except Exception:
        return None


def get_expense_by_id(expense_id, user_id):
    """
    Get a single expense by ID, with user_id verification.

    Args:
        expense_id: The expense's ID
        user_id: The user's ID (for security verification)

    Returns:
        Expense dict if found and belongs to user, None otherwise
    """
    db = get_db()
    cursor = db.cursor()
    cursor.execute('''
        SELECT id, user_id, amount, category, description, date
        FROM expenses
        WHERE id = ? AND user_id = ?
    ''', (expense_id, user_id))
    expense = cursor.fetchone()
    db.close()
    return dict(expense) if expense else None


def update_expense(expense_id, user_id, amount, category, description, date):
    """
    Update an existing expense, with user_id verification.

    Args:
        expense_id: The expense's ID
        user_id: The user's ID (for security)
        amount: New amount
        category: New category
        description: New description
        date: New date

    Returns:
        True if updated successfully, False if not found or unauthorized
    """
    try:
        db = get_db()
        cursor = db.cursor()
        # First verify the expense belongs to this user
        cursor.execute('SELECT id FROM expenses WHERE id = ? AND user_id = ?',
                      (expense_id, user_id))
        if not cursor.fetchone():
            db.close()
            return False

        # Now update it
        cursor.execute('''
            UPDATE expenses
            SET amount = ?, category = ?, description = ?, date = ?
            WHERE id = ? AND user_id = ?
        ''', (amount, category, description or None, date, expense_id, user_id))
        db.commit()
        db.close()
        return True
    except Exception:
        return False


def delete_expense(expense_id, user_id):
    """
    Delete an expense, with user_id verification.

    Args:
        expense_id: The expense's ID
        user_id: The user's ID (for security)

    Returns:
        True if deleted successfully, False if not found or unauthorized
    """
    try:
        db = get_db()
        cursor = db.cursor()
        # First verify the expense belongs to this user
        cursor.execute('SELECT id FROM expenses WHERE id = ? AND user_id = ?',
                      (expense_id, user_id))
        if not cursor.fetchone():
            db.close()
            return False

        # Now delete it
        cursor.execute('DELETE FROM expenses WHERE id = ? AND user_id = ?',
                      (expense_id, user_id))
        db.commit()
        db.close()
        return True
    except Exception:
        return False


def check_duplicate_expense(user_id, amount, description, date):
    """
    Check if an expense with same amount, description, and date already exists.

    Args:
        user_id: The user's ID
        amount: Expense amount
        description: Expense description
        date: Expense date (YYYY-MM-DD format)

    Returns:
        True if duplicate exists, False otherwise
    """
    db = get_db()
    cursor = db.cursor()
    cursor.execute('''
        SELECT id FROM expenses
        WHERE user_id = ? AND amount = ? AND date = ?
    ''', (user_id, amount, date))
    result = cursor.fetchone()
    db.close()
    return result is not None


def bulk_import_expenses(user_id, expenses_list):
    """
    Import multiple expenses at once.

    Args:
        user_id: The user's ID
        expenses_list: List of dicts with keys: amount, category, description, date

    Returns:
        Dict with keys:
        - success: Number of expenses imported
        - failed: Number of expenses that failed
        - duplicates: Number of duplicate expenses skipped
        - errors: List of error messages
    """
    db = get_db()
    cursor = db.cursor()

    stats = {
        'success': 0,
        'failed': 0,
        'duplicates': 0,
        'errors': []
    }

    for expense in expenses_list:
        try:
            amount = float(expense['amount'])
            category = expense['category']
            description = (expense.get('description') or '').strip() or None
            date = expense['date']

            # Validate expense
            if amount <= 0:
                stats['failed'] += 1
                stats['errors'].append(f"Invalid amount: {amount}")
                continue

            valid_categories = ['Bills', 'Food', 'Health', 'Transport']
            if category not in valid_categories:
                stats['failed'] += 1
                stats['errors'].append(f"Invalid category: {category}")
                continue

            # Check for duplicates
            if check_duplicate_expense(user_id, amount, description, date):
                stats['duplicates'] += 1
                continue

            # Insert expense
            cursor.execute('''
                INSERT INTO expenses (user_id, amount, category, description, date)
                VALUES (?, ?, ?, ?, ?)
            ''', (user_id, amount, category, description, date))

            stats['success'] += 1

        except Exception as e:
            stats['failed'] += 1
            stats['errors'].append(str(e))

    db.commit()
    db.close()
    return stats


# ================================================================ #
# ADMIN FUNCTIONS                                                   #
# ================================================================ #

def create_admin(email, password):
    """
    Create a new admin account with hashed password.

    Args:
        email: Admin email (must be unique)
        password: Admin password (will be hashed)

    Returns:
        Admin ID (int) if success, None if email already exists
    """
    try:
        db = get_db()
        cursor = db.cursor()
        password_hash = generate_password_hash(password)
        cursor.execute('''
            INSERT INTO admins (email, password_hash)
            VALUES (?, ?)
        ''', (email, password_hash))
        db.commit()
        admin_id = cursor.lastrowid
        db.close()
        return admin_id
    except sqlite3.IntegrityError:
        return None


def find_admin_by_email(email):
    """
    Find an admin by email address.

    Args:
        email: Admin email to search for

    Returns:
        Admin dict (with id, email, password_hash) or None if not found
    """
    db = get_db()
    cursor = db.cursor()
    cursor.execute('SELECT * FROM admins WHERE email = ?', (email,))
    admin = cursor.fetchone()
    db.close()
    return dict(admin) if admin else None


def get_admin_by_id(admin_id):
    """
    Get an admin by ID.

    Args:
        admin_id: The admin's ID

    Returns:
        Admin dict or None if not found
    """
    db = get_db()
    cursor = db.cursor()
    cursor.execute('SELECT id, email, created_at FROM admins WHERE id = ?', (admin_id,))
    admin = cursor.fetchone()
    db.close()
    return dict(admin) if admin else None


def verify_admin_password(password_hash, password):
    """
    Verify a plain text password against a stored admin hash.

    Args:
        password_hash: The hash stored in database
        password: Plain text password to verify

    Returns:
        True if password matches, False otherwise
    """
    return check_password_hash(password_hash, password)


def get_all_users():
    """
    Get all users with their expense counts.

    Returns:
        List of user dicts with additional field: expense_count
    """
    db = get_db()
    cursor = db.cursor()
    cursor.execute('''
        SELECT u.id, u.name, u.email, u.created_at, COUNT(e.id) as expense_count
        FROM users u
        LEFT JOIN expenses e ON u.id = e.user_id
        GROUP BY u.id
        ORDER BY u.created_at DESC
    ''')
    users = cursor.fetchall()
    db.close()
    return [dict(user) for user in users]


def get_all_expenses():
    """
    Get all expenses across all users with user info.

    Returns:
        List of expense dicts with user_name and user_email
    """
    db = get_db()
    cursor = db.cursor()
    cursor.execute('''
        SELECT e.id, e.user_id, e.amount, e.category, e.description, e.date, e.created_at,
               u.name as user_name, u.email as user_email
        FROM expenses e
        JOIN users u ON e.user_id = u.id
        ORDER BY e.date DESC
    ''')
    expenses = cursor.fetchall()
    db.close()
    return [dict(expense) for expense in expenses]


def delete_user(user_id):
    """
    Delete a user and all their associated data.

    Args:
        user_id: The user's ID to delete

    Returns:
        True if deleted successfully, False otherwise
    """
    try:
        db = get_db()
        cursor = db.cursor()

        # Delete expenses first (due to foreign key)
        cursor.execute('DELETE FROM expenses WHERE user_id = ?', (user_id,))

        # Delete activity logs
        cursor.execute('DELETE FROM activity_logs WHERE user_id = ?', (user_id,))

        # Delete user
        cursor.execute('DELETE FROM users WHERE id = ?', (user_id,))

        db.commit()
        db.close()
        return True
    except Exception:
        return False


# ================================================================ #
# ACTIVITY LOGGING FUNCTIONS                                        #
# ================================================================ #

def log_activity(user_id, action, details=None):
    """
    Log a user activity for audit trail.

    Args:
        user_id: The user's ID
        action: Action name (e.g., "expense_added", "expense_deleted", "login")
        details: Optional additional details about the action

    Returns:
        Log ID if successful, None if failed
    """
    try:
        db = get_db()
        cursor = db.cursor()
        cursor.execute('''
            INSERT INTO activity_logs (user_id, action, details)
            VALUES (?, ?, ?)
        ''', (user_id, action, details))
        db.commit()
        log_id = cursor.lastrowid
        db.close()
        return log_id
    except Exception:
        return None


def get_activity_logs(limit=100):
    """
    Get recent activity logs across all users.

    Args:
        limit: Maximum number of logs to return

    Returns:
        List of activity log dicts with user_name
    """
    db = get_db()
    cursor = db.cursor()
    cursor.execute('''
        SELECT al.id, al.user_id, al.action, al.details, al.created_at, u.name as user_name
        FROM activity_logs al
        LEFT JOIN users u ON al.user_id = u.id
        ORDER BY al.created_at DESC
        LIMIT ?
    ''', (limit,))
    logs = cursor.fetchall()
    db.close()
    return [dict(log) for log in logs]


def get_user_activity(user_id, limit=50):
    """
    Get activity logs for a specific user.

    Args:
        user_id: The user's ID
        limit: Maximum number of logs to return

    Returns:
        List of activity log dicts
    """
    db = get_db()
    cursor = db.cursor()
    cursor.execute('''
        SELECT id, user_id, action, details, created_at
        FROM activity_logs
        WHERE user_id = ?
        ORDER BY created_at DESC
        LIMIT ?
    ''', (user_id, limit))
    logs = cursor.fetchall()
    db.close()
    return [dict(log) for log in logs]


# ================================================================ #
# ANALYTICS FUNCTIONS                                               #
# ================================================================ #

def get_system_stats():
    """
    Get system-wide statistics.

    Returns:
        Dict with keys:
        - total_users: Number of registered users
        - total_expenses: Total number of expenses
        - total_amount: Total amount spent
        - avg_per_user: Average expenses per user
        - avg_amount: Average expense amount
    """
    db = get_db()
    cursor = db.cursor()

    # Get user count
    cursor.execute('SELECT COUNT(*) as count FROM users')
    total_users = cursor.fetchone()['count']

    # Get expense stats
    cursor.execute('''
        SELECT COUNT(*) as count, COALESCE(SUM(amount), 0) as total
        FROM expenses
    ''')
    result = dict(cursor.fetchone())
    total_expenses = result['count']
    total_amount = result['total']

    avg_per_user = total_expenses / total_users if total_users > 0 else 0
    avg_amount = total_amount / total_expenses if total_expenses > 0 else 0

    db.close()

    return {
        'total_users': total_users,
        'total_expenses': total_expenses,
        'total_amount': round(float(total_amount), 2),
        'avg_per_user': round(avg_per_user, 2),
        'avg_amount': round(avg_amount, 2)
    }


def get_expense_stats_by_category():
    """
    Get expense statistics grouped by category across all users.

    Returns:
        Dict with category -> {'count': int, 'total': float}
    """
    db = get_db()
    cursor = db.cursor()
    cursor.execute('''
        SELECT category, COUNT(*) as count, SUM(amount) as total
        FROM expenses
        GROUP BY category
        ORDER BY total DESC
    ''')
    results = cursor.fetchall()
    db.close()

    stats = {}
    for row in results:
        row_dict = dict(row)
        stats[row_dict['category']] = {
            'count': row_dict['count'],
            'total': round(float(row_dict['total']), 2)
        }
    return stats


def get_expense_trend(days=30):
    """
    Get daily expense totals for the last N days.

    Args:
        days: Number of days to look back

    Returns:
        List of dicts with keys: date, count, total
    """
    db = get_db()
    cursor = db.cursor()
    cursor.execute('''
        SELECT date, COUNT(*) as count, SUM(amount) as total
        FROM expenses
        WHERE date >= date('now', '-' || ? || ' days')
        GROUP BY date
        ORDER BY date DESC
    ''', (days,))
    results = cursor.fetchall()
    db.close()

    return [
        {
            'date': row['date'],
            'count': row['count'],
            'total': round(float(row['total']), 2)
        }
        for row in results
    ]
