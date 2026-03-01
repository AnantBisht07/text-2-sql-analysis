#!/usr/bin/env python3
"""
Seed the knowledge base with example queries for both e-commerce and virtual tables.
This gives the agent a head start in learning common query patterns.
"""
import json
from agno.knowledge.reader.text_reader import TextReader
from agents.sql.sql_agent import sql_agent_knowledge

# Virtual Table Examples (Gmail)
gmail_examples = [
    {
        "name": "Gmail - Latest Emails",
        "question": "Show me my latest emails",
        "query": "SELECT * FROM gmail_emails ORDER BY date DESC LIMIT 10",
        "summary": "Fetches the 10 most recent emails from Gmail inbox",
        "notes": "Uses virtual table gmail_emails via MCP. Returns sender, subject, date, snippet."
    },
    {
        "name": "Gmail - Unread Emails",
        "question": "Get my unread emails",
        "query": "SELECT * FROM gmail_emails WHERE is_unread = true ORDER BY date DESC LIMIT 10",
        "summary": "Fetches unread emails from Gmail",
        "notes": "Virtual table query. is_unread is a boolean field."
    },
    {
        "name": "Gmail - Emails from Specific Sender",
        "question": "Show me emails from Bob",
        "query": "SELECT * FROM gmail_emails WHERE sender LIKE '%bob%' ORDER BY date DESC LIMIT 10",
        "summary": "Fetches emails from a specific sender",
        "notes": "Uses LIKE for partial matching on sender field."
    }
]

# Virtual Table Examples (Slack)
slack_examples = [
    {
        "name": "Slack - Recent Messages",
        "question": "Get recent Slack messages",
        "query": "SELECT * FROM slack_messages ORDER BY ts DESC LIMIT 10",
        "summary": "Fetches recent Slack messages from channels",
        "notes": "Virtual table slack_messages via MCP. ts is timestamp field."
    }
]

# E-commerce Examples
ecommerce_examples = [
    {
        "name": "Top Customers by Revenue",
        "question": "Show me top customers by total revenue",
        "query": "SELECT c.customer_id, c.first_name, c.last_name, SUM(o.total) as total_revenue FROM ecommerce.customers c JOIN ecommerce.orders o ON c.customer_id = o.customer_id GROUP BY c.customer_id, c.first_name, c.last_name ORDER BY total_revenue DESC LIMIT 10",
        "summary": "Ranks customers by total order value",
        "notes": "Uses JOIN between customers and orders. Aggregates with SUM and GROUP BY."
    },
    {
        "name": "Recent Orders",
        "question": "Show me recent orders",
        "query": "SELECT order_id, customer_id, order_date, status, total FROM ecommerce.orders ORDER BY order_date DESC LIMIT 10",
        "summary": "Fetches most recent orders",
        "notes": "Simple query on orders table with date sorting."
    },
    {
        "name": "Products Low Stock",
        "question": "Which products are low on stock",
        "query": "SELECT product_id, name, stock_quantity FROM ecommerce.products WHERE stock_quantity < 10 ORDER BY stock_quantity ASC",
        "summary": "Finds products with low inventory",
        "notes": "Filters by stock_quantity threshold."
    }
]

def seed_knowledge_base():
    """Seed the knowledge base with example queries."""
    print("=" * 80)
    print("Seeding Knowledge Base with Example Queries")
    print("=" * 80)
    
    all_examples = gmail_examples + slack_examples + ecommerce_examples
    
    for example in all_examples:
        try:
            print(f"\nAdding: {example['name']}")
            
            sql_agent_knowledge.add_content(
                name=example['name'],
                text_content=json.dumps(example, ensure_ascii=False),
                reader=TextReader(),
                skip_if_exists=True,
            )
            
            print(f"  ✓ Added successfully")
            
        except Exception as e:
            print(f"  ✗ Error: {e}")
    
    print("\n" + "=" * 80)
    print("Knowledge Base Seeded!")
    print(f"Total examples added: {len(all_examples)}")
    print("  - Gmail queries: " + str(len(gmail_examples)))
    print("  - Slack queries: " + str(len(slack_examples)))
    print("  - E-commerce queries: " + str(len(ecommerce_examples)))
    print("=" * 80)

if __name__ == "__main__":
    seed_knowledge_base()
