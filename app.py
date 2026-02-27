import requests
from flask import Flask, render_template, request
from newsapi import NewsApiClient
from textblob import TextBlob

app = Flask(__name__)
newsapi = NewsApiClient(api_key='4dd5470c3966414e96689cc2bbce01aa')

# Predefined list of popular coins
CRYPTO_LIST = {
    'bitcoin': 'BTC',
    'ethereum': 'ETH',
    'solana': 'SOL',
    'cardano': 'ADA',
    'dogecoin': 'DOGE'
}

def get_crypto_data(coin_id):
    # Fetching live price and 24h change from CoinGecko
    url = f"https://api.coingecko.com/api/v3/simple/price?ids={coin_id}&vs_currencies=usd&include_24hr_change=true"
    response = requests.get(url).json()
    return response.get(coin_id, {})

@app.route('/')
def index():
    selected_coin = request.args.get('coin', 'bitcoin')
    
    # 1. Get Market Data
    market_data = get_crypto_data(selected_coin)
    price = market_data.get('usd', 0)
    change = market_data.get('usd_24h_change', 0)

    # 2. Get Related News
    news_data = newsapi.get_everything(q=selected_coin, language='en', sort_by='relevancy', page_size=10)
    articles = news_data.get('articles', [])

    processed_news = []
    pos, neg, neu = 0, 0, 0

    for art in articles:
        text = (art.get('title') or "") + " " + (art.get('description') or "")
        score = TextBlob(text).sentiment.polarity
        
        vibe = "Neutral"
        if score > 0.1: 
            vibe = "Positive"; pos += 1
        elif score < -0.1: 
            vibe = "Negative"; neg += 1
        else:
            neu += 1

        processed_news.append({
            'title': art.get('title'),
            'source': art.get('source', {}).get('name'),
            'vibe': vibe,
            'url': art.get('url')
        })

    sentiment_results = {'Positive': pos, 'Neutral': neu, 'Negative': neg}

    return render_template('index.html', 
                           coins=CRYPTO_LIST, 
                           selected_coin=selected_coin,
                           price=f"{price:,}",
                           change=round(change, 2),
                           articles=processed_news,
                           sentiment_data=sentiment_results)
if __name__ == '__main__':
    app.run(debug=True)