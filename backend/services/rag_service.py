
import json
import re

from pathlib import Path
from functools import lru_cache

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


BASE_DIR = Path(__file__).resolve().parents[2]

KNOWLEDGE_FILE = (
    BASE_DIR
    / "ai"
    / "knowledge_base"
    / "medical_knowledge.json"
)


@lru_cache(maxsize=1)
def load_knowledge():

    with open(
        KNOWLEDGE_FILE,
        "r",
        encoding="utf-8"
    ) as file:

        articles = json.load(file)

    documents = [
        article["title"] + " "
        + " ".join(article["keywords"]) + " "
        + article["content"]
        for article in articles
    ]

    vectorizer = TfidfVectorizer(
        stop_words="english",
        ngram_range=(1, 2)
    )

    matrix = vectorizer.fit_transform(documents)

    return articles, vectorizer, matrix


def retrieve_knowledge(question, limit=2):

    articles, vectorizer, matrix = load_knowledge()

    query_vector = vectorizer.transform([question])

    scores = cosine_similarity(
        query_vector,
        matrix
    ).flatten()

    indexes = scores.argsort()[::-1]

    results = []

    for index in indexes:

        if scores[index] < 0.05:
            continue

        article = dict(articles[index])

        article["relevance"] = round(
            float(scores[index]), 3
        )

        results.append(article)

        if len(results) >= limit:
            break

    return results


def build_context(articles):

    if not articles:

        return (
            "No relevant local reference was found. "
            "Do not invent supporting evidence."
        )

    return "\n\n".join(
        f"[{article['id']}] "
        f"{article['title']}: "
        f"{article['content']}"
        for article in articles
    )
