"""PSM Safety Twin: Dash UI over the existing read-only document dataset."""
import json
import sqlite3
from pathlib import Path
from urllib.parse import parse_qs

import dash_ag_grid as dag
import dash_cytoscape as cyto
import networkx as nx
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from dash import Dash, Input, Output, State, ctx, dcc, html, no_update
from dash.exceptions import PreventUpdate

from dashboard.services import COLORS, SafetyData, natural
from dashboard.layouts import readable_elements

cyto.load_extra_layouts()
DATA = SafetyData()
app = Dash(__name__, assets_folder=str(Path(__file__).parent / 'assets'),
           title='PSM Safety Twin', suppress_callback_exceptions=True,
           update_title='Loading PSM…')
server = app.server
NAV = [('overview', 'Overview'), ('graph', 'Graph explorer'), ('reconciliation', 'Reconciliation'),
       ('analytics', 'Analytics'), ('trace', 'Trace connections'), ('copilot', 'Copilot'), ('data', 'Data explorer')]
KINDS = list(COLORS)
GRAPH_STYLE = [
    {'selector': 'node', 'style': {'label': 'data(label)', 'background-color': 'data(color)',
                                  'width': 'data(size)', 'height': 'data(size)', 'shape': 'ellipse',
                                  'color': '#25343c', 'font-size': 16, 'font-family': 'IBM Plex Sans',
                                  'text-valign': 'bottom', 'text-margin-y': 5, 'border-width': 1,
                                  'border-color': '#ffffff', 'text-wrap': 'wrap', 'text-max-width': 144,
                                  'text-overflow-wrap': 'anywhere',
                                  'text-background-color': '#fafbfc', 'text-background-opacity': 1,
                                  'text-background-padding': 2}},
    {'selector': 'edge', 'style': {'width': 1, 'line-color': '#bac5c9', 'target-arrow-color': '#bac5c9',
                                  'target-arrow-shape': 'triangle', 'arrow-scale': .7, 'curve-style': 'bezier', 'opacity': .6}},
    {'selector': '.Node', 'style': {'color': '#245fa6', 'font-weight': 600}},
    {'selector': '.Loop, .Drawing', 'style': {'background-opacity': .6}},
    {'selector': '.focused', 'style': {'border-width': 3, 'border-color': '#184579', 'font-size': 18,
                                      'text-background-color': '#ffffff', 'text-background-opacity': 1, 'text-background-padding': 3}},
    {'selector': ':selected', 'style': {'border-color': '#121a20', 'border-width': 3, 'font-size': 18,
                                      'text-background-color': '#ffffff', 'text-background-opacity': 1}},
]


def button(text, identity=None, primary=False, **kwargs):
    return html.Button(text, id=identity, className='button' + (' primary' if primary else ''), **kwargs) if identity else html.Button(text, className='button', **kwargs)


def dropdown(identity, options, value, **kwargs):
    return dcc.Dropdown(id=identity, options=options, value=value, clearable=False, **kwargs)


def field(label, component):
    return html.Div([html.Label(label, htmlFor=getattr(component, 'id', '')), component], className='field')


def heading(title, subtitle=None, action=None):
    return html.Div([html.Div([html.H1(title), html.P(subtitle, className='subtitle') if subtitle else None]), action], className='page-heading')


def panel(title, children, subtitle=None, action=None, class_name=''):
    header = html.Div([html.Div([html.H2(title), html.P(subtitle, className='muted small') if subtitle else None]), action], className='panel-header')
    return html.Section([header] + (children if isinstance(children, list) else [children]), className='panel ' + class_name)


def notice(text, warning=False):
    return html.Div(text, className='notice' + (' warning' if warning else ''), role='status')


def interpretation(text):
    return html.Details([html.Summary('Interpretation'), html.P(text)], className='interpretation')


def stats(items):
    return html.Div([html.Div([html.Div(f'{value:,}', className='metric-value' + (' amber' if warning else '')), html.Div(label, className='metric-label')], className='metric') for label, value, warning in items], className='metrics')


def grid(identity, frame, columns=None, height=430, page_size=20):
    columns = columns or list(frame.columns)
    definitions = []
    for column in columns:
        definition = {'field': column, 'headerName': column.replace('_', ' '), 'minWidth': 135, 'flex': 1,
                      'tooltipField': column}
        if column in frame and pd.api.types.is_numeric_dtype(frame[column]):
            definition.update({'type': 'numericColumn', 'minWidth': 95})
        if column in ['Safeguard_Text', 'Cause_Text', 'Consequence_Text', 'Gap_Category', 'Risk_Integrity_Audit']:
            definition.update({'minWidth': 270, 'wrapText': False})
        if column == 'Gap_Category':
            definition['cellClassRules'] = {'unresolved-finding': 'data.Match_Status == 0'}
        definitions.append(definition)
    return dag.AgGrid(id=identity, rowData=frame.to_dict('records'), columnDefs=definitions,
                      defaultColDef={'sortable': True, 'filter': True, 'resizable': True},
                      className='ag-theme-quartz safety-grid', style={'height': height, 'width': '100%'},
                      dashGridOptions={'theme': 'legacy', 'pagination': True, 'paginationPageSize': page_size,
                                       'paginationPageSizeSelector': [20, 50, 100], 'animateRows': False,
                                       'rowHeight': 36, 'headerHeight': 36, 'tooltipShowDelay': 300,
                                       'rowSelection': {'mode': 'singleRow', 'checkboxes': False, 'enableClickSelection': True}})


def network(identity, graph, focus, height=400, layout='readable'):
    elements = DATA.elements(graph, focus)
    if layout in ['readable', 'preset']:
        elements = readable_elements(elements, focus, compact=identity == 'overview-network')
    return cyto.Cytoscape(id=identity, elements=elements, stylesheet=GRAPH_STYLE,
                          layout=network_layout(layout),
                          style={'width': '100%', 'height': f'{height}px'}, minZoom=.15, maxZoom=2.5,
                          responsive=True, autoungrabify=False, userPanningEnabled=True,
                          userZoomingEnabled=True, autoRefreshLayout=True)


def network_layout(name, live=False):
    if live:
        return {'name': 'cola', 'animate': True, 'infinite': True, 'fit': False,
                'avoidOverlap': True, 'nodeSpacing': 24, 'edgeLength': 120,
                'ungrabifyWhileSimulating': False}
    return {'name': 'preset' if name == 'readable' else name, 'animate': False, 'padding': 20, 'randomize': False,
            'nodeDimensionsIncludeLabels': True,
            'nodeRepulsion': 450000, 'nodeOverlap': 30, 'idealEdgeLength': 150,
            'componentSpacing': 100, 'numIter': 1000}


def plot(figure, height=300):
    figure.update_layout(template='simple_white', paper_bgcolor='white', plot_bgcolor='white',
                         font={'family': 'IBM Plex Sans', 'size': 12, 'color': '#5d5f60'},
                         margin={'l': 12, 'r': 18, 't': 12, 'b': 32}, height=height,
                         colorway=['#245fa6', '#b17a29', '#367454'])
    figure.update_xaxes(showline=False, gridcolor='#edf0f1')
    figure.update_yaxes(showline=False, gridcolor='#edf0f1')
    return dcc.Graph(figure=figure, style={'height': f'{height}px'}, config={'displaylogo': False, 'responsive': True}, className='chart')


def overview():
    summary = DATA.summary()
    counts = summary['tables']
    total = counts['Gap_Analysis_Report']
    percentage = summary['matched'] / total * 100 if total else 0
    neighbors = set(DATA.graph.successors('Node 1')) | set(DATA.graph.predecessors('Node 1'))
    groups = {}
    for node in sorted(neighbors, key=natural):
        groups.setdefault(DATA.graph.nodes[node].get('type'), []).append(node)
    chosen = ['Node 1']
    while len(chosen) < 9 and any(groups.values()):
        for members in groups.values():
            if members and len(chosen) < 9:
                chosen.append(members.pop(0))
    graph = DATA.graph.subgraph(chosen).copy()
    preview = DATA.gap(status='unresolved').head(4)
    rows = [html.Tr([html.Td(record.Extracted_Tag_Clean, className='identifier'), html.Td(record.Node_ID),
                     html.Td(record.Alarm_Type), html.Td(record.Gap_Category, className='muted')]) for record in preview.itertuples()]
    corpus = [('HAZOP scenarios', counts['Hazard_Scenarios']), ('Safeguards', counts['Safeguards']),
              ('Instruments', counts['Instruments']), ('Graph relationships', summary['graph_edges'])]
    return [heading('Study overview', action=dcc.Link('Open reconciliation', href='/reconciliation', className='button primary')),
            stats([('Study scopes', counts['Nodes'], False), ('Equipment', counts['Equipment'], False),
                   ('Register records', counts['AR_Master'], False), ('Unresolved checks', summary['unresolved'], True)]),
            html.Div([
                panel('Study graph', [html.Div([html.Span('Node 1', className='scope-tag'), html.Span(f'{len(graph)} entities', className='muted small')], className='scope-line'),
                      network('overview-network', graph, 'Node 1', 300, layout='preset'),
                      html.Div([html.Span('Study scope', className='legend-item teal'), html.Span('Equipment / instrument', className='legend-item slate'), html.Span('Hazard concept', className='legend-item amber')], className='legend')],
                      action=dcc.Link('Explore →', href='/graph', className='text-link')),
                html.Div([
                    panel('Reconciliation coverage', [html.Div([html.Div([html.Strong(f"{summary['matched']:,}"), html.Span('Candidate matches')]),
                                                               html.Div([html.Strong(f"{summary['unresolved']:,}", className='amber'), html.Span('Unresolved')])], className='coverage-counts'),
                          html.Div(html.Div(style={'width': f'{percentage:.2f}%'}), className='coverage-bar'),
                          html.P(f'{percentage:.1f}% of {total:,} checks have register candidates', className='small muted'),
                          html.P('Candidates awaiting review.', className='small')]),
                    panel('Study contents', html.Dl([html.Div([html.Dt(label), html.Dd(f'{value:,}')]) for label, value in corpus], className='facts')),
                ], className='stack'),
            ], className='overview-split'),
            panel('Unresolved alarm references', [html.Div(html.Table([html.Thead(html.Tr([html.Th('Tag'), html.Th('Study scope'), html.Th('Alarm intent'), html.Th('Finding')])), html.Tbody(rows)], className='overview-table'), className='table-scroll'),
                                                 dcc.Link(f"View all {summary['unresolved']:,} unresolved checks →", href='/reconciliation?status=unresolved', className='text-link bottom-link')]),
            html.P('Rebuilt ' + summary['updated'], className='page-footnote')]


def graph_page(search):
    focus = parse_qs(search.lstrip('?')).get('focus', ['Node 1'])[0]
    if focus not in DATA.graph:
        focus = 'Node 1'
    kind = DATA.graph.nodes[focus].get('type', 'Node')
    subgraph, truncated = DATA.subgraph(focus, depth=1)
    options = DATA.entities(kind)
    if focus not in [option['value'] for option in options]:
        options.insert(0, {'label': focus, 'value': focus})
    return [heading('Graph explorer'),
            html.Div([field('Entity type', dropdown('graph-type', KINDS, kind)),
                      field('Search entities', dcc.Input(id='graph-search', placeholder='Tag, ID or description', debounce=True)),
                      field('Focus entity', dropdown('graph-focus', options, focus)),
                      field('Neighborhood depth', dropdown('graph-depth', [1, 2, 3], 1)),
                      field('Layout', dropdown('graph-layout', [{'label': 'Readable', 'value': 'readable'}, {'label': 'Force-directed', 'value': 'cose'}, {'label': 'Hierarchy', 'value': 'breadthfirst'}, {'label': 'Circle', 'value': 'circle'}], 'readable'))], className='toolbar graph-toolbar'),
            html.Details([html.Summary('Display filters'), html.Div([
                field('Visible types', dcc.Dropdown(id='graph-visible-types', options=KINDS, value=KINDS, multi=True)),
                field('Minimum consequence severity', dcc.Slider(id='graph-severity', min=0, max=5, step=1, value=0, marks={0: 'All', 1: '1', 2: '2', 3: '3', 4: '4', 5: '5'}))], className='two-columns')], className='filters-details'),
            html.Div([panel('Document graph', [html.Div(id='graph-counts', className='graph-caption'),
                        html.Div([dcc.Checklist(id='graph-physics', options=[{'label': 'Live physics', 'value': 'live'}], value=[], className='physics-toggle'), html.Span('Drag nodes · Scroll to zoom', className='canvas-caption'), button('Zoom in', 'graph-zoom-in'), button('Zoom out', 'graph-zoom-out'), button('Fit view', 'graph-fit'), button('Download graph', 'graph-download'), button('Save image', 'graph-image'), dcc.Download(id='graph-file')], className='panel-actions'),
                        html.Div(focus, id='graph-readout', className='graph-readout', **{'aria-live': 'polite'}),
                        dcc.Loading(network('main-network', subgraph, focus, 460), type='circle')], class_name='graph-canvas'),
                      panel('Properties', html.Div(id='graph-inspector'), class_name='inspector')], className='graph-split'),
            interpretation('Edges represent document references and candidate matches, not physical flow or confirmed causes.')]


def reconciliation_page(search):
    status = parse_qs(search.lstrip('?')).get('status', ['all'])[0]
    if status not in ['all', 'matched', 'unresolved']:
        status = 'all'
    frame = DATA.gap(status=status)
    audit_options = sorted(DATA.table('Gap_Analysis_Report').Risk_Integrity_Audit.unique())
    scopes = sorted(DATA.table('Nodes').Node_ID, key=natural)
    columns = ['Check_ID', 'Extracted_Tag_Clean', 'Alarm_Type', 'Node_ID', 'Candidate_Count', 'Gap_Category', 'S', 'Risk_Integrity_Audit', 'Safeguard_Text']
    return [heading('Reconciliation'),
            html.Div([field('Match state', dropdown('gap-status', [{'label': 'All checks', 'value': 'all'}, {'label': 'Register candidates', 'value': 'matched'}, {'label': 'Unresolved checks', 'value': 'unresolved'}], status)),
                      field('Study scope', dropdown('gap-scope', [{'label': 'All scopes', 'value': 'all'}] + scopes, 'all')),
                      field('Severity audit', dropdown('gap-audit', [{'label': 'All audit states', 'value': 'all'}] + audit_options, 'all')),
                      field('Search records', dcc.Input(id='gap-search', placeholder='Tag or safeguard text', debounce=True))], className='toolbar'),
            html.Div([html.Div(id='gap-counts', className='muted'), button('Export filtered CSV', 'gap-export')], className='section-line'),
            dcc.Loading(grid('gap-grid', frame, columns, 425), type='circle'), dcc.Download(id='gap-file'),
            panel('Evidence for selected check', html.Div('Select a check to view its evidence.', id='gap-evidence', className='evidence-content')),
            interpretation('Matches are candidates for review. An unmatched reference does not establish that an alarm is absent.')]


def analytics_page():
    return [heading('Analytics'),
            html.Div([field('Entity types', dcc.Dropdown(id='analytics-types', options=KINDS, value=[kind for kind in KINDS if kind != 'Alarm'], multi=True)),
                      field('Dependency ranking', dropdown('analytics-rank', ['Equipment', 'Safeguard', 'Instrument'], 'Equipment'))], className='toolbar two-columns'),
            html.Div(id='analytics-charts'), interpretation('Degree counts document links, not safety criticality. Severity and likelihood are recorded categories, not probabilities.')]


def trace_page():
    return [heading('Trace connections'),
            html.Div([field('Search origin', dcc.Input(id='trace-search-source', value='Node 1', debounce=True)),
                      field('Search target', dcc.Input(id='trace-search-target', value='CON_1.1.1.1', debounce=True)),
                      field('Search mode', dropdown('trace-mode', [{'label': 'Document connections · either direction', 'value': 'document'}, {'label': 'Stored edge direction only', 'value': 'directed'}], 'document'))], className='toolbar'),
            html.Div([field('Origin entity', dropdown('trace-source', DATA.entities(search='Node 1'), 'Node 1')),
                      field('Target entity', dropdown('trace-target', DATA.entities(search='CON_1.1.1.1'), 'CON_1.1.1.1')),
                      button('Find connections', 'trace-run', primary=True)], className='toolbar trace-toolbar'),
            dcc.Loading(html.Div(id='trace-result', children=notice('Select two entities to trace a connection.')), type='circle')]


def copilot_page():
    models, status = DATA.ollama_models()
    return [heading('Copilot'),
            html.Div([field('Local Ollama model', dcc.Input(id='chat-model', value=models[0] if models else 'llama3.2', placeholder='Installed model name')),
                      html.Div(status, id='chat-model-status', className='muted small'), button('Refresh models', 'chat-refresh')], className='toolbar copilot-toolbar'),
            html.Div([html.H2('Ask a question'),
                      dcc.Textarea(id='chat-question', placeholder='Which safeguards are documented for Node 1?', className='question-input'),
                      html.Div([button('Ask with graph evidence', 'chat-send', primary=True), button('Clear conversation', 'chat-clear')], className='panel-actions')], className='panel question-panel'),
            dcc.Loading(html.Div(id='chat-thread'), type='circle'),
            interpretation('Answers use retrieved document records and require engineering review.')]


def data_page():
    tables, files = DATA.tables(), DATA.csv_files()
    return [heading('Data explorer'),
            html.Div([field('Source', dropdown('data-source', [{'label': 'SQLite tables', 'value': 'table'}, {'label': 'Input and output CSVs', 'value': 'csv'}], 'table')),
                      field('Table or file', dropdown('data-object', tables, 'Nodes')),
                      field('Search all records', dcc.Input(id='data-search', placeholder='Search any field', debounce=True)),
                      field('Preview row limit', dropdown('data-limit', [250, 1000, 5000], 250))], className='toolbar'),
            html.Div([html.Div(id='data-counts', className='muted'), button('Download filtered dataset', 'data-export')], className='section-line'),
            dcc.Loading(grid('data-grid', DATA.table('Nodes'), height=430), type='circle'), dcc.Download(id='data-file'),
            html.Details([html.Summary('Read-only SQL workspace'),
                          dcc.Textarea(id='sql-query', value='SELECT * FROM Nodes LIMIT 20;', className='sql-input'),
                          button('Run query', 'sql-run'), dcc.Loading(html.Div(id='sql-result'), type='circle')], className='sql-panel'),
            html.P('Search and export: full dataset. Column filters: preview only.', className='page-footnote')]


def layout():
    return html.Div([
        dcc.Location(id='url', refresh=False), dcc.Store(id='conversation', storage_type='session', data=[]),
        html.A('Skip to workspace', href='#workspace', className='skip-link'),
        html.Aside([html.Div([html.Img(src='/assets/mark.svg', alt='PSM graph mark'), html.Div([html.Strong('PSM'), html.Span('Safety Twin')])], className='brand'),
                    html.Div([html.Strong('Study workspace'), html.Span('HAZOP · Alarm register')], className='workspace-label'),
                    html.Details([html.Summary('Workspaces'), html.Nav([dcc.Link([html.Img(src=f'/assets/{slug}.svg', alt=''), html.Span(label)], href='/' + slug, id='nav-' + slug, className='nav-item') for slug, label in NAV], **{'aria-label': 'Main navigation'})], open=True, className='navigation-tree'),
                    html.Div([html.Strong('Document sources'), html.Span('HAZOP study'), html.Span('Alarm register'), html.Span('Drawing references')], className='source-tree'),
                    html.Div([html.Span('Synthetic study')], className='sidebar-footer')], className='sidebar'),
        html.Div([html.Header([html.Span(id='breadcrumb'), html.Div([html.Span(className='status-dot'), html.Span('Read only')], className='dataset-status')], className='frame-header'),
                  html.Main(dcc.Loading(html.Div(id='page', className='page'), type='dot', color='#525252'), id='workspace', className='workspace')], className='main-frame')], className='app-shell')


app.layout = layout


@app.callback(Output('page', 'children'), Output('breadcrumb', 'children'),
              *[Output('nav-' + slug, 'className') for slug, _ in NAV],
              Input('url', 'pathname'), Input('url', 'search'))
def route(pathname, search):
    slug = (pathname or '/overview').strip('/') or 'overview'
    if slug not in dict(NAV):
        slug = 'overview'
    factories = {'overview': overview, 'graph': lambda: graph_page(search or ''),
                 'reconciliation': lambda: reconciliation_page(search or ''), 'analytics': analytics_page,
                 'trace': trace_page, 'copilot': copilot_page, 'data': data_page}
    try:
        content = factories[slug]()
    except (OSError, ValueError, sqlite3.Error) as error:
        content = [heading('Dataset unavailable', 'The existing dataset could not be loaded.'), notice(str(error), warning=True)]
    return (content, ['Workspace', html.Span('/'), html.Strong(dict(NAV)[slug])], *['nav-item active' if slug == key else 'nav-item' for key, _ in NAV])


@app.callback(Output('graph-focus', 'options'), Output('graph-focus', 'value'), Input('graph-type', 'value'), Input('graph-search', 'value'), State('graph-focus', 'value'))
def graph_options(kind, search, current):
    options = DATA.entities(kind, search)
    values = [option['value'] for option in options]
    return options, current if current in values else (values[0] if values else None)


@app.callback(Output('main-network', 'elements'), Output('main-network', 'layout'), Output('graph-counts', 'children'),
              Input('graph-focus', 'value'), Input('graph-depth', 'value'), Input('graph-layout', 'value'),
              Input('graph-severity', 'value'), Input('graph-visible-types', 'value'), Input('graph-fit', 'n_clicks'), Input('graph-physics', 'value'))
def update_graph(focus, depth, layout_name, severity, types, fit_clicks=0, physics=None):
    graph, truncated = DATA.subgraph(focus, depth or 1, min_severity=severity or 0, types=types)
    caption = f'{len(graph):,} entities · {graph.number_of_edges():,} relationships'
    if truncated:
        caption += ' · 180-entity limit'
    elements = DATA.elements(graph, focus)
    if layout_name == 'readable':
        elements = readable_elements(elements, focus)
    return elements, network_layout(layout_name, live='live' in (physics or [])), caption


app.clientside_callback(
    """function(zin, zout, fit, elements, zoom, pan) {
        const trigger = (dash_clientside.callback_context.triggered[0] || {prop_id:''}).prop_id.split('.')[0];
        const initial = trigger === 'main-network';
        if (initial && window.innerWidth > 650) return [dash_clientside.no_update,dash_clientside.no_update];
        const apply = function() {
            // Dash Cytoscape publishes its active instance as window.cy.
            const cy = window.cy;
            if (!cy || cy.container().id !== 'main-network') return [dash_clientside.no_update,dash_clientside.no_update];
            if (trigger === 'graph-fit') {
                const box = cy.elements().boundingBox();
                const level = Math.max(.15,Math.min(2.5,(cy.width()-48)/Math.max(1,box.w),(cy.height()-48)/Math.max(1,box.h)));
                return [level,{x:cy.width()/2-(box.x1+box.w/2)*level,y:cy.height()/2-(box.y1+box.h/2)*level}];
            }
            const oldZoom = cy.zoom();
            const nextZoom = initial ? Math.max(oldZoom,.85) : Math.max(.15,Math.min(2.5,oldZoom*(trigger==='graph-zoom-in'?1.3:1/1.3)));
            const focus = cy.nodes('.focused');
            const center = {x:cy.width()/2,y:cy.height()/2};
            if (focus.length) {
                const pos = focus.position();
                return [nextZoom,{x:center.x-pos.x*nextZoom,y:center.y-pos.y*nextZoom}];
            }
            const pan = cy.pan();
            return [nextZoom,{x:center.x-(center.x-pan.x)*nextZoom/oldZoom,y:center.y-(center.y-pan.y)*nextZoom/oldZoom}];
        };
        return initial ? new Promise(resolve=>setTimeout(()=>resolve(apply()),200)) : apply();
    }""",
    Output('main-network', 'zoom'), Output('main-network', 'pan'),
    Input('graph-zoom-in', 'n_clicks'), Input('graph-zoom-out', 'n_clicks'), Input('graph-fit', 'n_clicks'), Input('main-network', 'elements'),
    State('main-network', 'zoom'), State('main-network', 'pan'), prevent_initial_call=True)


@app.callback(Output('graph-readout', 'children'), Input('main-network', 'mouseoverNodeData'),
              Input('main-network', 'tapNodeData'), Input('graph-focus', 'value'))
def graph_readout(hover, selected, focus):
    if ctx.triggered_id == 'graph-focus':
        return focus or 'Choose a focus entity.'
    entity = hover if ctx.triggered[0]['prop_id'].endswith('mouseoverNodeData') else selected
    return f"{entity['id']} · {entity.get('kind', '')}" if entity else focus


@app.callback(Output('graph-inspector', 'children'), Input('main-network', 'tapNodeData'), Input('main-network', 'tapEdgeData'), Input('graph-focus', 'value'))
def inspect_entity(node, edge, focus):
    if ctx.triggered_id == 'main-network' and edge and ctx.triggered[0]['prop_id'].endswith('tapEdgeData'):
        return [html.H3(edge.get('relation', '').replace('_', ' ').capitalize()), html.P(edge.get('source')), html.P('→ ' + edge.get('target', '')),
                notice('Candidate association requires review.' if edge.get('candidate') else 'Recorded document relationship.')]
    identity = focus if ctx.triggered_id == 'graph-focus' else (node or {}).get('id', focus)
    detail = DATA.detail(identity)
    if not detail:
        return html.P('No entity matches these filters.', className='empty-state')
    attributes = detail['attributes']
    return [html.Div(attributes.get('type', ''), className='small muted'), html.H3(identity, className='entity-title'),
            html.P(attributes.get('title', ''), className='entity-description'),
            html.Dl([html.Div([html.Dt(key.replace('_', ' ').capitalize()), html.Dd(str(value))]) for key, value in attributes.items() if key not in ['title', 'label', 'type']], className='facts compact'),
            html.P(f"{detail['degree']:,} connections", className='small muted'),
            html.Details([html.Summary('Connected records'), html.Div([html.Div([html.Span(row['Relationship'].replace('_', ' ').lower(), className='small muted'), html.P(row['Target'] if row['Source'] == identity else row['Source'], className='identifier')], className='connection-row') for row in detail['connections'][:30]], className='connections')])]


@app.callback(Output('graph-file', 'data'), Input('graph-download', 'n_clicks'), State('graph-focus', 'value'), State('graph-depth', 'value'), State('graph-severity', 'value'), State('graph-visible-types', 'value'), prevent_initial_call=True)
def export_graph(clicks, focus, depth, severity, types):
    graph, _ = DATA.subgraph(focus, depth, min_severity=severity, types=types)
    return dcc.send_string('\n'.join(nx.generate_graphml(graph)), 'psm-focused-graph.graphml')


@app.callback(Output('main-network', 'generateImage'), Input('graph-image', 'n_clicks'), prevent_initial_call=True)
def graph_image(clicks):
    return {'type': 'png', 'action': 'download', 'filename': 'psm-document-graph'}


@app.callback(Output('gap-grid', 'rowData'), Output('gap-counts', 'children'), Input('gap-status', 'value'), Input('gap-scope', 'value'), Input('gap-audit', 'value'), Input('gap-search', 'value'))
def gap_rows(status, scope, audit, search):
    frame = DATA.gap(status, scope, audit, search or '')
    matched = int(frame.Match_Status.astype(int).sum())
    return frame.to_dict('records'), f'{len(frame):,} checks · {matched:,} with register candidates · {len(frame) - matched:,} unresolved'


@app.callback(Output('gap-evidence', 'children'), Input('gap-grid', 'selectedRows'))
def gap_evidence(selected):
    if not selected:
        return 'Select a check to view its evidence.'
    record = selected[0]
    candidates = DATA.evidence(record)
    left = html.Div([html.Div('HAZOP reference', className='small muted'), html.H3(record['Extracted_Tag_Clean']),
                     html.P(record['Safeguard_Text']), html.Dl([html.Div([html.Dt(label), html.Dd(str(record.get(key, '')))]) for label, key in [('Scope', 'Node_ID'), ('Safeguard IDs', 'Safeguard_ID'), ('Consequence IDs', 'Consequence_ID'), ('Alarm intent', 'Alarm_Type'), ('Audit', 'Risk_Integrity_Audit')]], className='facts compact'),
                     html.Details([html.Summary('Cause and consequence text'), html.P(record['Cause_Text']), html.P(record['Consequence_Text'])])])
    right = html.Div([html.Div('Register evidence', className='small muted'),
                      html.H3(f'{len(candidates)} candidate record(s)'),
                      html.Div([html.Div([html.Strong(row['Alarm_ID'] + ' · ' + row['Signal_Tag']), html.P(f"Condition: {row['Alarm_Condition']} · Mode: {row['Mode_of_Operation'] or 'Normal / unspecified'}", className='small muted'),
                                         html.P(row['Required_Action'] or 'No operator action recorded.'), html.P(f"Response time: {row['Response_Time'] or 'Unspecified'} · Register source row {row['Source_Row']}", className='small muted')], className='candidate-record') for row in candidates]) if candidates else notice('No compatible register candidate. Review the source reference.', warning=True)])
    return html.Div([left, right], className='two-columns evidence-split')


@app.callback(Output('gap-file', 'data'), Input('gap-export', 'n_clicks'), State('gap-status', 'value'), State('gap-scope', 'value'), State('gap-audit', 'value'), State('gap-search', 'value'), prevent_initial_call=True)
def export_gap(clicks, status, scope, audit, search):
    return dcc.send_data_frame(DATA.gap(status, scope, audit, search or '').to_csv, 'psm-reconciliation.csv', index=False)


@app.callback(Output('analytics-charts', 'children'), Input('analytics-types', 'value'), Input('analytics-rank', 'value'))
def analytics(types, ranking):
    graph = DATA.graph
    counts = pd.Series([data.get('type') for _, data in graph.nodes(data=True)]).value_counts()
    selected = counts[counts.index.isin(types or [])].sort_values()
    distribution = go.Figure(go.Bar(x=selected.values, y=selected.index, orientation='h', marker_color='#245fa6'))
    distribution.update_layout(xaxis_title='Entities')
    ranked = sorted([(node, graph.degree(node)) for node, data in graph.nodes(data=True) if data.get('type') == ranking], key=lambda pair: (-pair[1], pair[0]))[:10]
    degree = go.Figure(go.Bar(x=[pair[1] for pair in ranked][::-1], y=[pair[0] for pair in ranked][::-1], orientation='h', marker_color='#245fa6'))
    degree.update_layout(xaxis_title='Recorded connections')
    hazards = DATA.table('Hazard_Scenarios')
    hazards['S'] = pd.to_numeric(hazards.S, errors='coerce')
    hazards['L'] = pd.to_numeric(hazards.L, errors='coerce')
    ratings = hazards.dropna(subset=['S', 'L'])
    matrix = ratings.groupby(['S', 'L']).size().unstack(fill_value=0)
    heat = go.Figure(go.Heatmap(z=matrix.values, x=matrix.columns.tolist(), y=matrix.index.tolist(), colorscale=[[0, '#f2f6f7'], [1, '#245fa6']], text=matrix.values, texttemplate='%{text}', hovertemplate='S=%{y}, L=%{x}: %{z} scenarios<extra></extra>'))
    heat.update_layout(xaxis_title='Recorded likelihood category', yaxis_title='Recorded severity category')
    gaps = DATA.gap()
    audit_counts = gaps.Risk_Integrity_Audit.value_counts().sort_values()
    audit = go.Figure(go.Bar(x=audit_counts.values, y=audit_counts.index, orientation='h', marker_color='#b17a29'))
    audit.update_layout(xaxis_title='Checks', yaxis={'tickfont': {'size': 11}})
    return [stats([('Selected entity types', len(selected), False), ('Entities in selection', int(selected.sum()), False),
                   ('Rated scenario rows', len(ratings), False), ('Alarm reference checks', len(gaps), False)]),
            html.Div([panel('Entity distribution', plot(distribution, 340)), panel(ranking + ' document dependencies', plot(degree, 340)),
                      panel('Recorded severity and likelihood', plot(heat, 330), 'Counts of scenario records; ordinal categories, not probabilities.'),
                      panel('Reconciliation audit states', plot(audit, 330))], className='analytics-grid')]


@app.callback(Output('trace-source', 'options'), Input('trace-search-source', 'value'))
def trace_source_options(search):
    return DATA.entities(search=search or '')


@app.callback(Output('trace-target', 'options'), Input('trace-search-target', 'value'))
def trace_target_options(search):
    return DATA.entities(search=search or '')


@app.callback(Output('trace-result', 'children'), Input('trace-run', 'n_clicks'), State('trace-source', 'value'), State('trace-target', 'value'), State('trace-mode', 'value'), prevent_initial_call=True)
def run_trace(clicks, source, target, mode):
    try:
        paths, message = DATA.paths(source, target, directed=mode == 'directed')
    except ValueError as error:
        return notice(str(error), warning=True)
    if not paths:
        return notice(message, warning=True)
    nodes = {node for path in paths for node in path}
    graph = DATA.graph.subgraph(nodes).copy()
    steps = []
    for number, path in enumerate(paths, 1):
        rows = []
        for origin, destination in zip(path, path[1:]):
            forward = DATA.graph.has_edge(origin, destination)
            edge = DATA.graph.edges[origin, destination] if forward else DATA.graph.edges[destination, origin]
            rows.append(html.Li([html.Span(origin, className='identifier'), html.Span(' → ' + destination, className='identifier'),
                                html.Div(edge.get('relation', '') + (' · traversed in reverse' if not forward else ''), className='small muted')]))
        steps.append(html.Details([html.Summary(f'Connection {number} · {len(path) - 1} steps'), html.Ol(rows, className='path-steps')], open=number == 1))
    return [notice(message), panel('Connection graph', network('trace-network', graph, source, 420)),
            panel('Relationship steps', html.Div(steps, className='trace-steps')),
            interpretation('Paths follow document links; they do not establish failure propagation.')]


@app.callback(Output('chat-model-status', 'children'), Output('chat-model', 'value'), Input('chat-refresh', 'n_clicks'), State('chat-model', 'value'), prevent_initial_call=True)
def refresh_models(clicks, current):
    models, status = DATA.ollama_models()
    return status + (': ' + ', '.join(models) if models else ''), current if current in models or not models else models[0]


@app.callback(Output('conversation', 'data'), Input('chat-send', 'n_clicks'), Input('chat-clear', 'n_clicks'), State('chat-question', 'value'), State('chat-model', 'value'), State('conversation', 'data'), prevent_initial_call=True,
              running=[(Output('chat-send', 'disabled'), True, False)])
def chat_message(send, clear, question, model, conversation):
    if ctx.triggered_id == 'chat-clear':
        return []
    if not question or not question.strip():
        raise PreventUpdate
    answer, evidence, focuses = DATA.chat(question.strip()[:4000], model or 'llama3.2')
    return ((conversation or []) + [{'question': question, 'answer': answer, 'evidence': evidence, 'focuses': focuses}])[-10:]


@app.callback(Output('chat-thread', 'children'), Input('conversation', 'data'))
def render_conversation(conversation):
    return [html.Article([html.Div('Your question', className='small muted'), html.H3(message['question']),
                          dcc.Markdown(message['answer'], dangerously_allow_html=False),
                          html.Details([html.Summary('Retrieved graph evidence' + (' · ' + ', '.join(message['focuses']) if message['focuses'] else '')),
                                        html.Pre(message['evidence'] or 'No evidence retrieved.')])], className='panel chat-answer') for message in reversed(conversation or [])]


@app.callback(Output('data-object', 'options'), Output('data-object', 'value'), Input('data-source', 'value'))
def source_options(source):
    options = DATA.tables() if source == 'table' else DATA.csv_files()
    return options, 'Nodes' if source == 'table' else options[0]


def selected_data(source, name, search):
    frame = DATA.table(name) if source == 'table' else DATA.csv(name)
    if search:
        frame = frame[frame.astype(str).apply(lambda column: column.str.contains(search, case=False, regex=False)).any(axis=1)]
    return frame


@app.callback(Output('data-grid', 'rowData'), Output('data-grid', 'columnDefs'), Output('data-counts', 'children'), Input('data-source', 'value'), Input('data-object', 'value'), Input('data-search', 'value'), Input('data-limit', 'value'))
def data_rows(source, name, search, limit):
    try:
        frame = selected_data(source, name, search)
    except (ValueError, OSError):
        return [], [], 'Choose a valid table or file.'
    definitions = [{'field': column, 'headerName': column.replace('_', ' '), 'minWidth': 160, 'flex': 1, 'tooltipField': column} for column in frame.columns]
    return frame.head(limit or 250).to_dict('records'), definitions, f'{len(frame):,} matching records · {len(frame.columns)} fields · previewing {min(len(frame), limit or 250):,}'


@app.callback(Output('data-file', 'data'), Input('data-export', 'n_clicks'), State('data-source', 'value'), State('data-object', 'value'), State('data-search', 'value'), prevent_initial_call=True)
def export_data(clicks, source, name, search):
    return dcc.send_data_frame(selected_data(source, name, search).to_csv, 'psm-dataset.csv', index=False)


@app.callback(Output('sql-result', 'children'), Input('sql-run', 'n_clicks'), State('sql-query', 'value'), prevent_initial_call=True)
def run_sql(clicks, query):
    try:
        frame, capped = DATA.query(query or '')
        return [html.P(f'{len(frame):,} rows returned' + (' · result capped at 1,000 rows' if capped else ''), className='muted'), grid('sql-grid', frame, height=300)]
    except Exception as error:
        return notice('Query could not run: ' + str(error), warning=True)


@server.get('/healthz')
def health():
    try:
        summary = DATA.summary()
        return {'status': 'ok', 'graph_nodes': summary['graph_nodes'], 'database': 'read-only'}
    except (OSError, ValueError):
        return {'status': 'unavailable'}, 503
