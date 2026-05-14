"""
Seed script for AI SQL Assistant.
Creates a sample MySQL database with demo tables for testing.

Usage:
    python scripts/seed_sample_db.py

Requires MySQL to be running and credentials in .env file.
"""

import sys
import os

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import create_engine, text
from utils.config import Config
from dotenv import load_dotenv

load_dotenv()

SAMPLE_DB_NAME = "sql_assistant_demo"

# SQL statements to create and populate the sample database
SETUP_SQL = [
    f"CREATE DATABASE IF NOT EXISTS `{SAMPLE_DB_NAME}`",
    f"USE `{SAMPLE_DB_NAME}`",

    # Departments table
    """
    CREATE TABLE IF NOT EXISTS departments (
        id INT AUTO_INCREMENT PRIMARY KEY,
        name VARCHAR(100) NOT NULL,
        location VARCHAR(100),
        budget DECIMAL(12, 2)
    )
    """,

    # Employees table
    """
    CREATE TABLE IF NOT EXISTS employees (
        id INT AUTO_INCREMENT PRIMARY KEY,
        first_name VARCHAR(50) NOT NULL,
        last_name VARCHAR(50) NOT NULL,
        email VARCHAR(100) UNIQUE,
        department_id INT,
        salary DECIMAL(10, 2),
        hire_date DATE,
        is_active BOOLEAN DEFAULT TRUE,
        FOREIGN KEY (department_id) REFERENCES departments(id)
    )
    """,

    # Products table
    """
    CREATE TABLE IF NOT EXISTS products (
        id INT AUTO_INCREMENT PRIMARY KEY,
        name VARCHAR(200) NOT NULL,
        category VARCHAR(100),
        price DECIMAL(10, 2) NOT NULL,
        stock_quantity INT DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """,

    # Orders table
    """
    CREATE TABLE IF NOT EXISTS orders (
        id INT AUTO_INCREMENT PRIMARY KEY,
        employee_id INT,
        product_id INT,
        quantity INT NOT NULL,
        total_amount DECIMAL(10, 2),
        order_date DATE,
        status ENUM('pending', 'shipped', 'delivered', 'cancelled') DEFAULT 'pending',
        FOREIGN KEY (employee_id) REFERENCES employees(id),
        FOREIGN KEY (product_id) REFERENCES products(id)
    )
    """,
]

# Sample data
SEED_DATA = [
    # Departments
    """
    INSERT IGNORE INTO departments (id, name, location, budget) VALUES
    (1, 'Engineering', 'Building A', 500000.00),
    (2, 'Marketing', 'Building B', 250000.00),
    (3, 'Sales', 'Building C', 300000.00),
    (4, 'Human Resources', 'Building A', 150000.00),
    (5, 'Finance', 'Building D', 200000.00)
    """,

    # Employees
    """
    INSERT IGNORE INTO employees (id, first_name, last_name, email, department_id, salary, hire_date, is_active) VALUES
    (1, 'Alice', 'Johnson', 'alice@company.com', 1, 95000.00, '2020-03-15', TRUE),
    (2, 'Bob', 'Smith', 'bob@company.com', 1, 88000.00, '2021-06-01', TRUE),
    (3, 'Carol', 'Williams', 'carol@company.com', 2, 72000.00, '2019-11-20', TRUE),
    (4, 'David', 'Brown', 'david@company.com', 3, 65000.00, '2022-01-10', TRUE),
    (5, 'Eve', 'Davis', 'eve@company.com', 3, 70000.00, '2021-08-25', TRUE),
    (6, 'Frank', 'Miller', 'frank@company.com', 4, 60000.00, '2020-05-12', TRUE),
    (7, 'Grace', 'Wilson', 'grace@company.com', 5, 82000.00, '2018-09-03', TRUE),
    (8, 'Henry', 'Taylor', 'henry@company.com', 1, 105000.00, '2017-04-18', TRUE),
    (9, 'Ivy', 'Anderson', 'ivy@company.com', 2, 68000.00, '2023-02-14', TRUE),
    (10, 'Jack', 'Thomas', 'jack@company.com', 3, 62000.00, '2022-07-30', FALSE)
    """,

    # Products
    """
    INSERT IGNORE INTO products (id, name, category, price, stock_quantity) VALUES
    (1, 'Laptop Pro 15', 'Electronics', 1299.99, 50),
    (2, 'Wireless Mouse', 'Electronics', 29.99, 200),
    (3, 'Standing Desk', 'Furniture', 549.99, 30),
    (4, 'Mechanical Keyboard', 'Electronics', 89.99, 150),
    (5, 'Office Chair Ergonomic', 'Furniture', 399.99, 45),
    (6, 'Monitor 27 inch', 'Electronics', 449.99, 75),
    (7, 'Webcam HD', 'Electronics', 69.99, 120),
    (8, 'Desk Lamp LED', 'Accessories', 34.99, 180),
    (9, 'USB-C Hub', 'Electronics', 49.99, 100),
    (10, 'Notebook Pack', 'Stationery', 12.99, 500)
    """,

    # Orders
    """
    INSERT IGNORE INTO orders (id, employee_id, product_id, quantity, total_amount, order_date, status) VALUES
    (1, 1, 1, 1, 1299.99, '2024-01-15', 'delivered'),
    (2, 2, 4, 1, 89.99, '2024-01-20', 'delivered'),
    (3, 3, 2, 3, 89.97, '2024-02-01', 'shipped'),
    (4, 4, 3, 1, 549.99, '2024-02-10', 'pending'),
    (5, 5, 6, 2, 899.98, '2024-02-15', 'delivered'),
    (6, 1, 7, 1, 69.99, '2024-03-01', 'shipped'),
    (7, 8, 5, 1, 399.99, '2024-03-05', 'delivered'),
    (8, 6, 8, 2, 69.98, '2024-03-10', 'pending'),
    (9, 7, 9, 3, 149.97, '2024-03-15', 'cancelled'),
    (10, 9, 10, 10, 129.90, '2024-03-20', 'shipped'),
    (11, 2, 1, 1, 1299.99, '2024-04-01', 'pending'),
    (12, 3, 4, 2, 179.98, '2024-04-05', 'delivered')
    """,
]


def seed_database():
    """Create and populate the sample database."""
    # Connect without specifying a database first
    base_url = (
        f"mysql+pymysql://{Config.MYSQL_USER}:{Config.MYSQL_PASSWORD}"
        f"@{Config.MYSQL_HOST}:{Config.MYSQL_PORT}/"
    )

    engine = create_engine(base_url)

    print(f"Connecting to MySQL at {Config.MYSQL_HOST}:{Config.MYSQL_PORT}...")

    try:
        with engine.connect() as conn:
            # Create database and tables
            for sql in SETUP_SQL:
                conn.execute(text(sql))
                conn.commit()
            print(f"✅ Database '{SAMPLE_DB_NAME}' and tables created.")

            # Insert sample data
            for sql in SEED_DATA:
                try:
                    conn.execute(text(sql))
                    conn.commit()
                except Exception as e:
                    print(f"⚠️ Data insert warning (may already exist): {e}")

            print("✅ Sample data inserted.")

            # Verify
            conn.execute(text(f"USE `{SAMPLE_DB_NAME}`"))
            for table in ["departments", "employees", "products", "orders"]:
                result = conn.execute(text(f"SELECT COUNT(*) FROM `{table}`"))
                count = result.scalar()
                print(f"   📋 {table}: {count} rows")

        print(f"\n🎉 Done! Use database name: {SAMPLE_DB_NAME}")
        print(f"   Update your .env: MYSQL_DATABASE={SAMPLE_DB_NAME}")

    except Exception as e:
        print(f"❌ Error: {e}")
        print("\nMake sure MySQL is running and your .env credentials are correct.")
        sys.exit(1)

    finally:
        engine.dispose()


if __name__ == "__main__":
    seed_database()
