from threading import Lock

from flask import Flask, jsonify, request
from werkzeug.exceptions import BadRequest, HTTPException, NotFound

app = Flask(__name__)
articles: dict[int, dict[str, object]] = {}
_articles_lock = Lock()


@app.errorhandler(HTTPException)
def handle_http_exception(error: HTTPException):
    response = jsonify({"error": error.description})
    response.status_code = error.code or 500
    return response


def _json_object() -> dict:
    data = request.get_json(silent=True)
    if data is None:
        raise BadRequest("JSON body is required")
    if not isinstance(data, dict):
        raise BadRequest("JSON object is required")
    return data


def _require_title(data: dict) -> str:
    title = data.get("title")
    if not isinstance(title, str) or not title.strip():
        raise BadRequest("title is required")
    return title


@app.get("/articles")
def list_articles():
    with _articles_lock:
        return jsonify(list(articles.values()))


@app.get("/articles/<int:article_id>")
def get_article(article_id: int):
    with _articles_lock:
        article = articles.get(article_id)
        if article is None:
            raise NotFound("Article not found")
        return jsonify(article)


@app.post("/articles")
def create_article():
    title = _require_title(_json_object())
    with _articles_lock:
        article_id = max(articles, default=0) + 1
        article = {"id": article_id, "title": title}
        articles[article_id] = article
        return jsonify(article), 201


@app.put("/articles/<int:article_id>")
def update_article(article_id: int):
    title = _require_title(_json_object())
    with _articles_lock:
        article = articles.get(article_id)
        if article is None:
            raise NotFound("Article not found")
        article["title"] = title
        return jsonify(article)


@app.delete("/articles/<int:article_id>")
def delete_article(article_id: int):
    with _articles_lock:
        if article_id not in articles:
            raise NotFound("Article not found")
        del articles[article_id]
        return "", 204


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000)
