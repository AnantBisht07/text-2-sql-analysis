#!/usr/bin/env python3
"""Create sample customers table for Phase 3 testing"""
import psycopg

conn = psycopg.connect(
    host='doltgres-test',
    port=5432,
    user='postgres',
    password='password',
    dbname='postgres'
)
cursor = conn.cursor()

# Create customers table
cursor.execute('''
CREATE TABLE IF NOT EXISTS customers (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100),
    email VARCHAR(100),
    country VARCHAR(50),
    age INT,
    premium BOOLEAN
)
''')

# Insert sample data
cursor.execute('''
INSERT INTO customers (name, email, country, age, premium) VALUES
('Alice Johnson', 'alice@example.com', 'USA', 25, true),
('Bob Smith', 'bob@example.com', 'UK', 30, false),
('Charlie Brown', 'charlie@example.com', 'Canada', 35, true),
('David Wilson', 'david@example.com', 'USA', 40, false),
('Eve Davis', 'eve@example.com', 'Australia', 28, true)
ON CONFLICT DO NOTHING
''')

conn.commit()
print('✅ Customers table created with 5 sample records')

# Verify
cursor.execute('SELECT COUNT(*) FROM customers')
count = cursor.fetchone()[0]
print(f'✅ Total customers: {count}')

cursor.close()
conn.close()
