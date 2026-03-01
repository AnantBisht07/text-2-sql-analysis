# Multi-Dataset SQL Agent Pipeline Documentation

This document provides detailed setup and usage instructions for the automated data pipelines.

## Overview

The Multi-Dataset SQL Agent supports multiple data sources with **fully automated** knowledge base generation. When you run a pipeline, it:

1. **Loads data** into PostgreSQL
2. **Auto-generates** schema knowledge (table descriptions, column info)
3. **Creates sample queries** with LLM enrichment
4. **Populates PGVector** embeddings for semantic search
5. **Auto-registers** the dataset in UI (no manual steps!)

## Available Pipelines

### Northwind Trading

Classic trading database with customers, orders, and products.

```bash
docker compose exec agent-os python -m scripts.run_northwind_pipeline
```

Options:
- `--reset` - Clear existing data and reload
- `--skip-download` - Use cached data
- `--skip-insights` - Skip report insights generation

### Olist E-Commerce

Brazilian marketplace data from 2016-2018.

```bash
docker compose exec agent-os python -m scripts.run_olist_pipeline
```

### Meta Ads (Facebook/Instagram)

Requires Meta API credentials.

**Setup:**
1. Copy `scripts/meta_ads/.env.example` to `scripts/meta_ads/.env`
2. Configure your Meta API credentials:
   ```
   META_APP_ID=your_app_id
   META_APP_SECRET=your_secret
   META_ACCESS_TOKEN=your_token
   META_AD_ACCOUNT_ID=act_123456789
   ```

**Run:**
```bash
docker compose exec agent-os python -m scripts.run_meta_ads_pipeline
```

Options:
- `--skip-sync` - Use cached JSON data
- `--skip-insights` - Skip report generation
- `--days 180` - Fetch N days of historical data

## Auto-Registration

Datasets are **automatically registered** in `datasets/registry.py` after pipeline completion. This means:

- ✅ No manual file editing required
- ✅ Dataset appears in UI immediately
- ✅ Agent can switch to it using "switch to [dataset]"

## Architecture

```
Pipeline → Data Loading → Auto-Knowledge Generator → PGVector KB → Registry Update
                                    ↓
                          semantic_model.py (for system prompt)
                          common_queries.sql (sample queries)
                          *.json (table schemas)
```

## Troubleshooting

**Pipeline fails with module error:**
- Ensure you're running inside Docker container
- Run: `docker compose up -d agent-os`

**Dataset not appearing in UI:**
- Check logs for "Auto-registered" message
- Verify entry exists in `datasets/registry.py`

**Knowledge base empty:**
- Run pipeline with `--reset` flag
- Check PGVector connection in compose.yaml
