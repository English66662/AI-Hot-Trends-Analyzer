# 🤖 AI Hot Trends Analyzer (Stable Version)
# ===========================================

import json
import os
from datetime import datetime

import requests
from bs4 import BeautifulSoup
from flask import Flask, render_template_string, request

app = Flask(__name__)

NEWS_API_KEY = os.getenv("NEWS_API_KEY", "")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
DATA_FILE = "data/history.json"

HEADERS = {
    "User-Agent": "Mozilla/5.0"
}

TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <title>AI Trends</title>
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <style>
        body {
            font-family: Arial, sans-serif;
            background: #111827;
            color: white;
            margin: 0;
            padding: 30px;
        }

        .card {
            background: #1f2937;
            padding: 20px;
            margin-bottom: 20px;
            border-radius: 12px;
        }

        input {
            padding: 10px;
            width: 300px;
        }

        button {
            padding: 10px 16px;
            cursor: pointer;
        }

        ul {
            line-height: 1.8;
        }

        pre {
            white-space: pre-wrap;
        }
    </style>
</head>
<body>

<h1>🤖 AI 热点趋势分析平台</h1>

<div class="card">
    <h2>AI 趋势分析</h2>
    <pre>{{ ai }}</pre>
</div>

<div class="card">
    <h2>近7天热点趋势</h2>
    <canvas id="chart"></canvas>
</div>

<div class="card">
    <h2>AI 问答</h2>
    <form method="post">
        <input name="q" placeholder="例如：最近科技趋势如何？" />
        <button type="submit">提问</button>
    </form>
    <p>{{ answer }}</p>
</div>

<div class="card">
    <h2>微博热搜</h2>
    <ul>
        {% for item in weibo %}
        <li>{{ item }}</li>
        {% endfor %}
    </ul>
</div>

<div class="card">
    <h2>知乎热榜</h2>
    <ul>
        {% for item in zhihu %}
        <li>{{ item }}</li>
        {% endfor %}
    </ul>
</div>

<div class="card">
    <h2>新闻热点</h2>
    <ul>
        {% for item in news %}
        <li>{{ item }}</li>
        {% endfor %}
    </ul>
</div>

<script>
const chartData = {
    labels: {{ dates | tojson }},
    datasets: [{
        label: '热点数量',
        data: {{ counts | tojson }},
        borderWidth: 2
    }]
};

new Chart(document.getElementById('chart'), {
    type: 'line',
    data: chartData
});
</script>

</body>
</html>
"""


def safe_request(url, method="GET", **kwargs):
    try:
        kwargs.setdefault("timeout", 10)

        if method == "POST":
            response = requests.post(url, **kwargs)
        else:
            response = requests.get(url, **kwargs)

        response.raise_for_status()
        return response

    except requests.RequestException:
        return None


# -------------------------
# 数据获取
# -------------------------
def fetch_weibo_hot():
    response = safe_request(
        "https://s.weibo.com/top/summary",
        headers=HEADERS
    )

    if not response:
        return ["微博热搜获取失败"]

    soup = BeautifulSoup(response.text, "html.parser")

    results = []

    for item in soup.select("tbody tr")[1:11]:
        tag = item.select_one("td.td-02 a")

        if tag:
            results.append(tag.text.strip())

    return results or ["暂无微博热搜数据"]



def fetch_zhihu_hot():
    response = safe_request(
        "https://www.zhihu.com/hot",
        headers=HEADERS
    )

    if not response:
        return ["知乎热榜获取失败"]

    soup = BeautifulSoup(response.text, "html.parser")

    results = [
        item.text.strip()
        for item in soup.select(".HotItem-title")[:10]
    ]

    return results or ["暂无知乎热榜数据"]



def fetch_news():
    if not NEWS_API_KEY:
        return ["未配置 NEWS_API_KEY"]

    response = safe_request(
        f"https://newsapi.org/v2/top-headlines?country=us&apiKey={NEWS_API_KEY}"
    )

    if not response:
        return ["新闻获取失败"]

    try:
        data = response.json()
    except ValueError:
        return ["新闻数据解析失败"]

    return [
        article.get("title", "无标题")
        for article in data.get("articles", [])[:10]
    ] or ["暂无新闻数据"]


# -------------------------
# 历史数据
# -------------------------
def load_history():
    if not os.path.exists(DATA_FILE):
        return []

    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return []



def save_history(today):
    history = load_history()

    if not history or history[-1].get("date") != today["date"]:
        history.append(today)

    history = history[-7:]

    os.makedirs("data", exist_ok=True)

    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(history, f, ensure_ascii=False, indent=2)


# -------------------------
# OpenAI
# -------------------------
def call_openai(prompt):
    if not OPENAI_API_KEY:
        return "未配置 OPENAI_API_KEY，AI 功能不可用。"

    response = safe_request(
        "https://api.openai.com/v1/chat/completions",
        method="POST",
        headers={
            "Authorization": f"Bearer {OPENAI_API_KEY}",
            "Content-Type": "application/json"
        },
        json={
            "model": "gpt-4o-mini",
            "messages": [
                {
                    "role": "user",
                    "content": prompt
                }
            ]
        }
    )

    if not response:
        return "AI 服务请求失败。"

    try:
        data = response.json()
        return data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, ValueError):
        return "AI 返回数据异常。"


# -------------------------
# AI分析
# -------------------------
def ai_analysis(today, history):
    prompt = f"""
分析以下热点数据：

今日数据：{today}
历史数据：{history}

输出：
1. 热点总结
2. 趋势分析
3. 未来预测
"""

    return call_openai(prompt)


# -------------------------
# AI问答
# -------------------------
def ai_qa(question, history):
    prompt = f"基于历史热点数据 {history} 回答问题：{question}"
    return call_openai(prompt)


@app.route("/", methods=["GET", "POST"])
def index():
    weibo = fetch_weibo_hot()
    zhihu = fetch_zhihu_hot()
    news = fetch_news()

    today = {
        "date": datetime.now().strftime("%Y-%m-%d"),
        "data": weibo + zhihu + news
    }

    history = load_history()

    ai_text = ai_analysis(today, history)

    save_history(today)

    updated_history = load_history()

    dates = [item.get("date", "") for item in updated_history]
    counts = [len(item.get("data", [])) for item in updated_history]

    answer = ""

    if request.method == "POST":
        question = request.form.get("q", "").strip()

        if question:
            answer = ai_qa(question, updated_history)

    return render_template_string(
        TEMPLATE,
        ai=ai_text,
        answer=answer,
        weibo=weibo,
        zhihu=zhihu,
        news=news,
        dates=dates,
        counts=counts
    )


# -------------------------
# 测试
# -------------------------
def test_load_history_empty():
    if os.path.exists(DATA_FILE):
        os.remove(DATA_FILE)

    history = load_history()

    assert history == []



def test_save_history():
    sample = {
        "date": "2099-01-01",
        "data": ["test"]
    }

    save_history(sample)

    history = load_history()

    assert isinstance(history, list)
    assert history[-1]["date"] == "2099-01-01"



def test_fetch_news_without_key():
    global NEWS_API_KEY

    original_key = NEWS_API_KEY
    NEWS_API_KEY = ""

    result = fetch_news()

    assert result == ["未配置 NEWS_API_KEY"]

    NEWS_API_KEY = original_key


if __name__ == "__main__":
    test_load_history_empty()
    test_save_history()
    test_fetch_news_without_key()

    try:
        app.run(
            host="127.0.0.1",
            port=5000,
            debug=False,
            use_reloader=False,
            threaded=False
        )
    except SystemExit:
        print("Flask 服务启动失败，请检查当前运行环境是否支持 Web 服务。")
