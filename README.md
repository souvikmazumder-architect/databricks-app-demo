# databricks-app-demo
databricks-app-demo

# Store Alerts Databricks App

A **Databricks App** built with **Python Dash** that connects directly to **Unity Catalog** via a Databricks SQL Warehouse to view, visualize, and insert store alert records in real time.

## Overview

This application provides an interactive web interface for managing store operations data stored in `fresh_market_lab_int.legacy_store_ops.store_alerts`. It authenticates automatically using the Databricks App service principal credentials and renders live warehouse data in both tabular and graphical formats.

## Key Features

- **Live Unity Catalog Integration:** Queries and writes directly to `fresh_market_lab_int.legacy_store_ops.store_alerts` using `databricks-sql-connector` and `databricks.sdk.core.Config`.
- **Interactive Data Grid:** Displays store alert records in a paginated, sortable, and filterable **Dash AG Grid** (`20` rows per page) with automatic ISO date serialization.
- **Net Sales Visualization:** Renders a **Plotly Express** scatter plot mapping `Net Sales` across stores (`<store_id> - <store_name>`), with a fallback chart if the table is empty or unreachable.
- **New Record Entry Modal:** Includes a Bootstrap modal form (`Enter new record?`) allowing users to insert new store records directly into Unity Catalog with built-in validation:
  - Prevents empty submissions.
  - Checks for duplicate `store_id` values before inserting.
  - Automatically refreshes the AG Grid upon a successful insert.
- **Diagnostics & Security:** Initializes startup crash/exception logging (`app_diagnostics`) before app execution and configures Content Security Policy (CSP) headers (`security`) for the underlying Flask server.

## Tech Stack

- **Framework:** Plotly Dash, Dash Bootstrap Components, Dash AG Grid
- **Data & Visualization:** Pandas, Plotly Express
- **Databricks Integration:** `databricks-sql-connector`, `databricks-sdk`

## Configuration

| Environment Variable | Description | Default |
| :--- | :--- | :--- |
| `DATABRICKS_WAREHOUSE_HTTP_PATH` | HTTP path of the target Databricks SQL Warehouse | `/sql/1.0/warehouses/30b70d25420f87af` |
| `HOST` | Network interface to bind the Dash server | `0.0.0.0` |
| `DASH_DEBUG` | Enables local debug mode when set to `true` | Disabled (`False`) |

## Project Structure

- `app.py` – Main Dash application, SQL Warehouse query/insert logic, UI layout, and callbacks.
- `app_diagnostics.py` – Early bootstrap crash and exception logging.
- `security.py` – Server security and CSP hash configuration.


