# --- diagnostics bootstrap: install crash/exception logging before app code ---
import os as _diag_os
import sys as _diag_sys

_diag_dir = _diag_os.path.dirname(_diag_os.path.abspath(__file__))
if _diag_dir not in _diag_sys.path:
    _diag_sys.path.insert(0, _diag_dir)
import app_diagnostics  # noqa: E402

app_diagnostics.install_diagnostics()
# --- end diagnostics bootstrap ---

import os
from datetime import date, datetime

import pandas as pd
from dash import Dash, dcc, html, Input, Output, State, no_update
import plotly.express as px
import dash_bootstrap_components as dbc
import dash_ag_grid as dag
from databricks import sql
from databricks.sdk.core import Config

import security

# Initialize the Dash app with Bootstrap styling
dash_app = Dash(__name__, external_stylesheets=[dbc.themes.BOOTSTRAP])

chart_data = pd.DataFrame({'x': [x for x in range(30)],
                           'y': [2 ** x for x in range(30)]})

ALERTS_TABLE = 'fresh_market_lab_int.legacy_store_ops.store_alerts'
WAREHOUSE_HTTP_PATH = os.getenv(
    'DATABRICKS_WAREHOUSE_HTTP_PATH',
    '/sql/1.0/warehouses/30b70d25420f87af')  # Serverless Starter Warehouse

# Form fields for entering a new record: (column, label, input type, step)
ALERT_COLUMNS = [
    ('store_id', 'Store Id', 'number', 1),
    ('net_sales', 'Net Sales', 'number', 'any'),
    ('store_name', 'Store Name', 'text', None),
    ('city', 'City', 'text', None),
    ('state', 'State', 'text', None),
    ('region', 'Region', 'text', None),
    ('store_format', 'Store Format', 'text', None),
    ('square_feet', 'Square Feet', 'number', 1),
    ('open_date', 'Open Date', 'date', None),
    ('daily_sales_target', 'Daily Sales Target', 'number', 'any'),
    ('attainment_pct', 'Attainment Pct', 'number', 'any'),
    ('status', 'Status', 'text', None),
]


def get_connection(http_path):
    """Connect using the app service principal's credentials."""
    cfg = Config()
    server_hostname = cfg.host
    if server_hostname.startswith('https://'):
        server_hostname = server_hostname.replace('https://', '')
    elif server_hostname.startswith('http://'):
        server_hostname = server_hostname.replace('http://', '')
    return sql.connect(
        server_hostname=server_hostname,
        http_path=http_path,
        credentials_provider=lambda: cfg.authenticate,
        _use_arrow_native_complex_types=False,
    )


def read_table(table_name):
    """Read a Unity Catalog table and return it as a pandas DataFrame."""
    with get_connection(WAREHOUSE_HTTP_PATH) as conn:
        with conn.cursor() as cursor:
            cursor.execute(f'SELECT * FROM {table_name}')
            df = cursor.fetchall_arrow().to_pandas()
    # date/datetime objects are not JSON-serializable for AgGrid
    df = df.map(lambda v: v.isoformat() if isinstance(v, (date, datetime)) else v)
    return df


def insert_record(values):
    """Insert a new row into the alerts table. Only provided columns are set."""
    columns = list(values)
    column_list = ', '.join(columns)
    placeholders = ', '.join(['?'] * len(columns))
    with get_connection(WAREHOUSE_HTTP_PATH) as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                f'INSERT INTO {ALERTS_TABLE} ({column_list}) VALUES ({placeholders})',
                [values[c] for c in columns])


def delete_records(store_ids):
    """Delete rows for the given store ids from the alerts table."""
    placeholders = ', '.join(['?'] * len(store_ids))
    with get_connection(WAREHOUSE_HTTP_PATH) as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                f'DELETE FROM {ALERTS_TABLE} WHERE store_id IN ({placeholders})',
                list(store_ids))


def store_id_exists(store_id):
    """Check whether a record with this store id already exists."""
    with get_connection(WAREHOUSE_HTTP_PATH) as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                f'SELECT 1 FROM {ALERTS_TABLE} WHERE store_id = ? LIMIT 1',
                [store_id])
            return cursor.fetchone() is not None


try:
    store_alerts_df = read_table(ALERTS_TABLE)
    table_error = None
except Exception as exc:  # keep the app running even if the query fails
    store_alerts_df = pd.DataFrame()
    table_error = str(exc)

# Sales chart: x = "<store id> - <store name>", y = net sales
def build_sales_chart(df):
    """Build the scatter chart from the current table contents."""
    if df.empty:
        return px.scatter(chart_data, x='x', y='y',
                          labels={'x': 'Apps', 'y': 'Fun with data'},
                          template='simple_white')
    chart_df = df.sort_values('store_id').copy()
    chart_df['store'] = (chart_df['store_id'].astype(str)
                         + ' - ' + chart_df['store_name'].astype(str))
    fig = px.scatter(
        chart_df, x='store', y='net_sales',
        labels={'store': 'Store (id - name)', 'net_sales': 'Net Sales'},
        template='simple_white')
    fig.update_xaxes(tickangle=45)
    return fig


sales_chart = build_sales_chart(store_alerts_df)

# --- new-record modal form ---
record_form_fields = []
for col, label, inp_type, step in ALERT_COLUMNS:
    input_kwargs = {'id': f'input-{col}', 'type': inp_type, 'placeholder': label}
    if step is not None:
        input_kwargs['step'] = step
    record_form_fields.append(dbc.Row([
        dbc.Col(html.Label(label, htmlFor=f'input-{col}'), width=4),
        dbc.Col(dbc.Input(**input_kwargs), width=8),
    ], className='mb-2'))

new_record_modal = dbc.Modal([
    dbc.ModalHeader(dbc.ModalTitle('Enter a new store alert record')),
    dbc.ModalBody(record_form_fields),
    dbc.ModalFooter([
        html.Div(id='modal-feedback', className='me-auto text-danger'),
        dbc.Button('Cancel', id='modal-cancel-btn', color='secondary', className='me-2'),
        dbc.Button('Insert record', id='modal-insert-btn', color='primary'),
    ]),
], id='new-record-modal', is_open=False, size='lg', scrollable=True)

# Define the app layout
dash_app.layout = dbc.Container([
    dbc.Row([dbc.Col(html.H1('Hello Souvik!!!'), width=12)]),
    dbc.Row([dbc.Col(html.H3('Store Sales App (fresh_market_lab_int.legacy_store_ops.store_alerts)'),
                     width=12)]),
    dbc.Row([dbc.Col([
        dbc.Button('Add New Store?', id='enter-new-record-btn',
                    color='primary', className='mb-3 me-2'),
        dbc.Button('Update', id='update-record-btn',
                   color='primary', className='mb-3 me-2'),
        dbc.Button('Delete', id='delete-record-btn',
                   color='danger', className='mb-3'),
        html.Div(id='table-feedback'),
    ], width=12)]),
    dbc.Row([dbc.Col(dbc.Alert(f'Could not load {ALERTS_TABLE}: {table_error}',
                               color='danger') if table_error else None, width=12)]),
    dbc.Row([dbc.Col(
        dag.AgGrid(
            id='store-alerts-table',
            columnDefs=(
                [{'headerName': 'Action', 'field': 'action',
                  'checkboxSelection': True,
                  'headerCheckboxSelection': True}] +
                [{'headerName': c.replace('_', ' ').title(), 'field': c}
                 for c in store_alerts_df.columns]),
            rowData=store_alerts_df.to_dict('records'),
            defaultColDef={'resizable': True, 'sortable': True, 'filter': True},
            columnSize='responsiveSizeToFit',
            dashGridOptions={'pagination': True, 'paginationPageSize': 20,
                             'rowSelection': 'multiple'},
        ), width=12)]),
    new_record_modal,
    dcc.Graph(
        id='net-sales-scatter',
        figure=sales_chart,
        style={'height': '500px', 'width': f'{min(100 + 50 * 30, 1000)}px'}
    )
], fluid=True)


@dash_app.callback(
    Output('new-record-modal', 'is_open'),
    Input('enter-new-record-btn', 'n_clicks'),
    Input('modal-cancel-btn', 'n_clicks'),
    State('new-record-modal', 'is_open'),
    prevent_initial_call=True)
def toggle_new_record_modal(open_clicks, cancel_clicks, is_open):
    """Open/close the 'Enter new record?' dialog."""
    if open_clicks or cancel_clicks:
        return not is_open
    return is_open


@dash_app.callback(
    Output('store-alerts-table', 'rowData', allow_duplicate=True),
    Output('net-sales-scatter', 'figure', allow_duplicate=True),
    Output('new-record-modal', 'is_open', allow_duplicate=True),
    Output('modal-feedback', 'children'),
    Input('modal-insert-btn', 'n_clicks'),
    [State(f'input-{col}', 'value') for col, _, _, _ in ALERT_COLUMNS],
    prevent_initial_call=True)
def insert_new_record(_clicks, *field_values):
    """Validate the form, insert the row, and refresh the table."""
    values = {}
    for (col, _label, _inp_type, _step), raw in zip(ALERT_COLUMNS, field_values):
        if raw is None or (isinstance(raw, str) and not raw.strip()):
            continue  # fields left blank become NULL
        values[col] = raw.strip() if isinstance(raw, str) else raw
    if not values:
        return (no_update, no_update, no_update,
                'Enter at least one value before inserting.')
    store_id = values.get('store_id')
    try:
        if store_id is not None and store_id_exists(store_id):
            return (no_update, no_update, no_update,
                    f'A record for store id {store_id} already exists. '
                    'Edit the existing row or use a different id.')
        insert_record(values)
        refreshed = read_table(ALERTS_TABLE)
    except Exception as exc:
        return no_update, no_update, no_update, f'Insert failed: {exc}'
    return refreshed.to_dict('records'), build_sales_chart(refreshed), False, None


@dash_app.callback(
    Output('store-alerts-table', 'rowData', allow_duplicate=True),
    Output('net-sales-scatter', 'figure', allow_duplicate=True),
    Output('store-alerts-table', 'selectedRows'),
    Output('table-feedback', 'children'),
    Output('table-feedback', 'className'),
    Input('delete-record-btn', 'n_clicks'),
    State('store-alerts-table', 'selectedRows'),
    prevent_initial_call=True)
def delete_selected_rows(_clicks, selected_rows):
    """Delete every row whose checkbox is selected, then refresh the table."""
    if not selected_rows:
        return (no_update, no_update, no_update,
                'Select at least one row before deleting.', 'text-danger')
    store_ids = [row.get('store_id') for row in selected_rows
                 if row.get('store_id') is not None]
    if not store_ids:
        return (no_update, no_update, no_update,
                'Selected rows have no store id; nothing was deleted.',
                'text-danger')
    try:
        delete_records(store_ids)
        refreshed = read_table(ALERTS_TABLE)
    except Exception as exc:
        return (no_update, no_update, no_update,
                f'Delete failed: {exc}', 'text-danger')
    return (refreshed.to_dict('records'), build_sales_chart(refreshed), [],
            f'Deleted {len(store_ids)} record(s) successfully.',
            'text-success')


security.init_app(dash_app.server, extra_script_sources=dash_app.csp_hashes())

if __name__ == '__main__':
    # Databricks Apps sets PORT for Dash but not a host, and Dash defaults to
    # 127.0.0.1, so bind all interfaces. Debug mode stays off (it exposes the
    # Werkzeug debugger); set DASH_DEBUG=true to enable it for local development.
    dash_app.run(host=os.getenv("HOST", "0.0.0.0"))
