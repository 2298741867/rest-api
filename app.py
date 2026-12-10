from flask import Flask, jsonify, request
from werkzeug.exceptions import BadRequest, NotFound

app = Flask(__name__)
articles = {}

@app.get("/articles")
def list_articles():
    return jsonify(list(articles.values()))

@app.get("/articles/<int:article_id>")
def get_article(article_id):
    article = articles.get(article_id)
    if article is None:
        raise NotFound("Article not found")
    return jsonify(article)

@app.post("/articles")
def create_article():
    data = request.get_json(silent=True) or {}
    if not data.get("title"):
        raise BadRequest("title is required")

    article_id = max(articles, default=0) + 1
    article = {"id": article_id, "title": data["title"]}
    articles[article_id] = article
    return jsonify(article), 201

@app.delete("/articles/<int:article_id>")
def delete_article(article_id):
    if article_id not in articles:
        raise NotFound("Article not found")
    del articles[article_id]
    return "", 204
