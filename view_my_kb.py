"""
Quick KB Viewer - See your saved queries
Run: python view_my_kb.py
"""
import psycopg2
import os
from dotenv import load_dotenv

load_dotenv()

conn = psycopg2.connect(
    host=os.getenv('DB_HOST'),
    port=int(os.getenv('DB_PORT')),
    database=os.getenv('DB_DATABASE'),
    user=os.getenv('DB_USER'),
    password=os.getenv('DB_PASS')
)

cursor = conn.cursor()

print('\n' + '='*80)
print('YOUR KNOWLEDGE BASE - SAVED QUERIES')
print('='*80 + '\n')

cursor.execute('SELECT COUNT(*) FROM ai.query_knowledge')
total = cursor.fetchone()[0]
print(f'Total Saved: {total} queries\n')

cursor.execute('''
    SELECT id, user_query, confidence_score, created_at
    FROM ai.query_knowledge
    ORDER BY created_at DESC
    LIMIT 20
''')

for id, query, score, created in cursor.fetchall():
    # Clean up the query (remove IMPORTANT prefix)
    clean_query = query.replace('IMPORTANT: Your Google Analytics data is already loaded in the table:', '').strip()
    if len(clean_query) > 100:
        clean_query = clean_query[:100] + '...'

    print(f'[{id}] {clean_query}')
    print(f'    Score: {score}/10 | Created: {created}')
    print()

print('='*80)
print(f'To view full details: SELECT * FROM ai.query_knowledge WHERE id = X')
print('='*80 + '\n')

cursor.close()
conn.close()
