import dash
from dash import dcc, html, Input, Output
import dash_bootstrap_components as dbc
import yfinance as yf
import pandas as pd
import numpy as np
from newsapi import NewsApiClient
from textblob import TextBlob
import plotly.graph_objects as go
from plotly.subplots import make_subplots

# --- CONFIGURATION ---
NEWS_API_KEY = '4dd5470c3966414e96689cc2bbce01aa'  
newsapi = NewsApiClient(api_key=NEWS_API_KEY)

app = dash.Dash(__name__, external_stylesheets=[dbc.themes.CYBORG])

def get_sentiment(text):
    if not text: 
        return "Neutral", "secondary"
    score = TextBlob(text).sentiment.polarity
    if score > 0.05: return "Positive", "success"
    if score < -0.05: return "Negative", "danger"
    return "Neutral", "secondary"

# --- APP LAYOUT ---
app.layout = dbc.Container([
    dbc.Row([
        dbc.Col(html.H1("CRYPTO INTEL COMMAND", className="text-info text-center my-4 fw-bold"), width=12)
    ]),

    dbc.Row([
        dbc.Col(id='price-card-output', width=4),
        dbc.Col(id='change-card-output', width=4),
        dbc.Col(id='sharpe-card-output', width=4),
    ], className="mb-4"),

    dbc.Row([
        dbc.Col([
            dbc.Card([
                dbc.CardBody([
                    dbc.Row([
                        dbc.Col(html.H5("Market Analysis", className="card-title"), width=6),
                        dbc.Col(
                            dcc.Dropdown(
                                id='coin-select',
                                options=[
                                    {'label': 'Bitcoin (BTC)', 'value': 'BTC-USD'},
                                    {'label': 'Ethereum (ETH)', 'value': 'ETH-USD'},
                                    {'label': 'Solana (SOL)', 'value': 'SOL-USD'},
                                    {'label': 'Cardano (ADA)', 'value': 'ADA-USD'}
                                ],
                                value='BTC-USD', className="text-dark"
                            ), width=6
                        ),
                    ], className="mb-3"),
                    dcc.Graph(id='main-chart'),
                    dcc.Interval(id='auto-update', interval=60*1000, n_intervals=0)
                ])
            ], className="shadow")
        ], width=8),

        dbc.Col([
            dbc.Card([
                dbc.CardHeader("Sentiment Intelligence", className="bg-info text-black fw-bold"),
                dbc.CardBody(id='news-list', style={'height': '600px', 'overflowY': 'auto'})
            ], className="shadow")
        ], width=4)
    ])
], fluid=True)

# --- CALLBACK LOGIC ---
@app.callback(
    [Output('price-card-output', 'children'),
     Output('change-card-output', 'children'),
     Output('sharpe-card-output', 'children'),
     Output('main-chart', 'figure'),
     Output('news-list', 'children')],
    [Input('coin-select', 'value'),
     Input('auto-update', 'n_intervals')]
)
def update_dashboard(coin, n):
    try:
        # FIX 1: Use group_by='ticker' or flatten the multi-index
        df = yf.download(coin, period='7d', interval='15m', progress=False)
        
        # If the dataframe has a MultiIndex (common in new yfinance versions), flatten it
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)

        df = df.dropna(subset=['Open', 'High', 'Low', 'Close'])

        if df.empty:
            raise ValueError("Empty Dataframe")

    except Exception as e:
        print(f"Error: {e}")
        empty_fig = go.Figure().update_layout(template="plotly_dark", title="Waiting for Data...")
        err_msg = dbc.Card([dbc.CardBody([html.H5("Status"), html.P("Connecting to Exchange...")])])
        return err_msg, err_msg, err_msg, empty_fig, [html.P("Loading News...")]

    # 2. CALCULATE INDICATORS
    # Ensure data is treated as a 1D Series for rolling calculations
    close_prices = df['Close'].squeeze() 
    
    df['MA20'] = close_prices.rolling(window=20).mean()
    df['STD'] = close_prices.rolling(window=20).std()
    df['Upper'] = df['MA20'] + (df['STD'] * 2)
    df['Lower'] = df['MA20'] - (df['STD'] * 2)

    delta = close_prices.diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
    rs = gain / loss
    df['RSI'] = 100 - (100 / (1 + rs))

    returns = close_prices.pct_change().dropna()
    sharpe = (returns.mean() / returns.std() * np.sqrt(len(returns))) if len(returns) > 1 and returns.std() != 0 else 0

    # 3. CONSTRUCT GRAPHS
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.08, row_heights=[0.7, 0.3])
    
    fig.add_trace(go.Candlestick(x=df.index, open=df['Open'], high=df['High'], low=df['Low'], close=df['Close'], name="Price"), row=1, col=1)
    fig.add_trace(go.Scatter(x=df.index, y=df['Upper'], line=dict(color='rgba(0, 150, 255, 0.2)'), name="BB Upper"), row=1, col=1)
    fig.add_trace(go.Scatter(x=df.index, y=df['Lower'], fill='tonexty', fillcolor='rgba(0, 150, 255, 0.05)', line=dict(color='rgba(0, 150, 255, 0.2)'), name="BB Lower"), row=1, col=1)
    fig.add_trace(go.Scatter(x=df.index, y=df['RSI'], line=dict(color='#f39c12'), name="RSI"), row=2, col=1)
    
    fig.add_hline(y=70, line_dash="dash", line_color="red", row=2, col=1)
    fig.add_hline(y=30, line_dash="dash", line_color="green", row=2, col=1)
    
    fig.update_layout(template="plotly_dark", height=600, margin=dict(t=10, b=10, l=10, r=10), xaxis_rangeslider_visible=False)

    # 4. KPI CARDS
    curr_price = float(close_prices.iloc[-1])
    first_price = float(close_prices.iloc[0])
    pct_change = ((curr_price - first_price) / first_price) * 100

    p_card = dbc.Card([dbc.CardBody([html.H6("Current Price", className="text-muted"), html.H3(f"${curr_price:,.2f}")])])
    c_card = dbc.Card([dbc.CardBody([html.H6("24h Performance", className="text-muted"), html.H3(f"{pct_change:+.2f}%", className="text-success" if pct_change > 0 else "text-danger")])])
    s_card = dbc.Card([dbc.CardBody([html.H6("Sharpe Ratio", className="text-muted"), html.H3(f"{float(sharpe):.2f}", className="text-info")])])

    # 5. NEWS FEED
    news_items = []
    try:
        query = coin.split('-')[0]
        raw_news = newsapi.get_everything(q=query, language='en', sort_by='publishedAt', page_size=8)
        articles = raw_news.get('articles', [])
        
        for art in articles:
            vibe, color = get_sentiment(art['title'])
            news_items.append(html.Div([
                html.Small(f"{art['source']['name']} • {vibe}", className=f"text-{color} fw-bold"),
                html.A(html.P(art['title'], className="text-white mb-2 small"), href=art['url'], target="_blank", style={'textDecoration': 'none'})
            ], className="border-bottom border-secondary mb-3 pb-2"))
    except:
        news_items = [html.P("News service temporarily unavailable.")]

    return p_card, c_card, s_card, fig, news_items

if __name__ == '__main__':
    app.run(debug=True)