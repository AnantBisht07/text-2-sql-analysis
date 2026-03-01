"""
Show exactly how queries are saved in RAG (Doltgres + Qdrant).
"""
import psycopg2
import json

DB_CONFIG = {
    'host': 'localhost',
    'port': 5433,
    'dbname': 'postgres',
    'user': 'postgres',
    'password': 'password'
}

print("\n" + "="*80)
print("HOW QUERIES ARE SAVED IN RAG SYSTEM")
print("="*80)

try:
    conn = psycopg2.connect(**DB_CONFIG)
    cursor = conn.cursor()

    # Get table structure first
    print("\n[STEP 1] TABLE STRUCTURE (ai.sql_agent_knowledge)")
    print("-" * 80)
    cursor.execute("""
        SELECT column_name, data_type, character_maximum_length
        FROM information_schema.columns
        WHERE table_schema = 'ai' AND table_name = 'sql_agent_knowledge'
        ORDER BY ordinal_position;
    """)

    print("\nColumns:")
    for col_name, data_type, max_length in cursor.fetchall():
        length_info = f"({max_length})" if max_length else ""
        print(f"  - {col_name}: {data_type}{length_info}")

    # Get actual saved queries with ALL fields
    print("\n" + "="*80)
    print("[STEP 2] ACTUAL SAVED QUERIES (Full Details)")
    print("="*80)

    cursor.execute("""
        SELECT
            id,
            name,
            qdrant_point_id,
            meta_data,
            content,
            filters,
            created_at,
            updated_at
        FROM ai.sql_agent_knowledge
        ORDER BY created_at DESC;
    """)

    queries = cursor.fetchall()

    print(f"\nTotal Queries Saved: {len(queries)}\n")

    for i, (id, name, qdrant_point_id, meta_data, content, filters, created_at, updated_at) in enumerate(queries, 1):
        print(f"\n{'='*80}")
        print(f"QUERY #{i}")
        print('='*80)

        print(f"\n[DATABASE FIELDS]")
        print(f"  ID: {id}")
        print(f"  Name: {name}")
        print(f"  Qdrant Point ID: {qdrant_point_id}")
        print(f"  Content: {content[:100] if content else 'None'}...")
        print(f"  Created: {created_at}")
        print(f"  Updated: {updated_at}")

        # Show filters if any
        if filters:
            print(f"\n[FILTERS] (For multi-tenant isolation)")
            try:
                if isinstance(filters, str):
                    filters_dict = json.loads(filters)
                else:
                    filters_dict = filters
                print(json.dumps(filters_dict, indent=2))
            except:
                print(f"  {filters}")

        # Parse and display meta_data (JSONB)
        if meta_data:
            print(f"\n[META DATA] (Stored as JSONB)")
            try:
                if isinstance(meta_data, str):
                    meta_dict = json.loads(meta_data)
                else:
                    meta_dict = meta_data

                print(json.dumps(meta_dict, indent=2))

                # Highlight key fields
                print(f"\n[KEY INFORMATION]")
                print(f"  Question: {meta_dict.get('question', 'N/A')}")
                print(f"  Query: {meta_dict.get('query', 'N/A')}")
                print(f"  Summary: {meta_dict.get('summary', 'N/A')}")
                print(f"  Tables: {meta_dict.get('tables', 'N/A')}")

            except Exception as e:
                print(f"  [Error parsing JSON: {e}]")
                print(f"  Raw: {str(meta_data)[:200]}...")
        else:
            print(f"\n[META DATA]: None")

    # Show the link to Qdrant
    print("\n" + "="*80)
    print("[STEP 3] HYBRID ARCHITECTURE (Doltgres + Qdrant)")
    print("="*80)

    print("""
DOLTGRES (PostgreSQL + Git)              QDRANT (Vector DB)
┌─────────────────────────┐              ┌─────────────────────┐
│ ai.sql_agent_knowledge  │              │ sql_agent_vectors   │
├─────────────────────────┤              ├─────────────────────┤
│ • id (UUID)             │              │ • point_id (UUID)   │
│ • name (text)           │◄─────────────┤ • vector [1536D]    │
│ • qdrant_point_id ──────┼──────────────┤   (OpenAI embed)    │
│ • meta_data (JSONB)     │    LINK      │ • payload (JSON)    │
│   - question            │              │   - name            │
│   - query               │              │                     │
│   - summary             │              │                     │
│   - tables              │              │                     │
│ • user_id               │              │                     │
│ • project_id            │              │                     │
│ • created_at            │              │                     │
└─────────────────────────┘              └─────────────────────┘
    """)

    # Show how search works
    print("\n" + "="*80)
    print("[STEP 4] HOW RAG SEARCH WORKS")
    print("="*80)

    print("""
1. USER QUERY
   "Show me customers from Germany"
        ↓
2. GENERATE EMBEDDING (OpenAI)
   [0.123, -0.456, 0.789, ..., 0.321]  (1536 dimensions)
        ↓
3. SEARCH QDRANT (Vector Similarity)
   Find top 3 similar vectors using cosine distance
   Returns: [point_id_1, point_id_2, point_id_3] with scores
        ↓
4. FETCH FROM DOLTGRES (Enrich with metadata)
   SELECT * FROM ai.sql_agent_knowledge
   WHERE qdrant_point_id IN (point_id_1, point_id_2, point_id_3)
        ↓
5. RETURN TO AGENT
   Agent sees:
   - Similar question: "Show customers from France"
   - SQL pattern: SELECT * FROM customers WHERE country = ?
   - Agent adapts: Replace 'France' with 'Germany'
        ↓
6. GENERATE BETTER SQL (Using learned pattern)
   SELECT * FROM northwind.customers WHERE country = 'Germany'
    """)

    # Show how to save
    print("\n" + "="*80)
    print("[STEP 5] HOW TO SAVE NEW QUERIES")
    print("="*80)

    print("""
METHOD 1: Manual Save (Currently Used)
--------------------------------------
1. Run query via /api/v1/chat
2. Agent executes SQL and returns results
3. Agent asks: "Would you like me to save this query?"
4. User replies: "Yes, save it"
5. Agent calls: save_validated_query(
       name="Customer Query",
       question="Show customers from Germany",
       query="SELECT * FROM customers WHERE country='Germany'",
       summary="Filters customers by country",
       notes="Case-sensitive"
   )
6. System:
   - Generates OpenAI embedding
   - Saves to Qdrant (vector + payload)
   - Saves to Doltgres (metadata + qdrant_point_id)
   - Creates Dolt commit: "Saved query: Customer Query"

METHOD 2: Automatic Save (Not Implemented)
------------------------------------------
Every successful query auto-saved without confirmation.
(See ENABLE_AUTO_SAVE_RAG.md for implementation)
    """)

    cursor.close()
    conn.close()

    print("\n" + "="*80)
    print("[SUCCESS] RAG data structure explained!")
    print("="*80 + "\n")

except Exception as e:
    print(f"\n[ERROR] {e}\n")
