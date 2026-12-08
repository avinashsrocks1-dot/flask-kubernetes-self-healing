
from flask import Flask, jsonify

app = Flask(__name__)


@app.route("/")
def home():
    return jsonify({
        "message": "Hello! Welcome to Project 1.",
        "application": "Flask Kubernetes Demo",
        "status": "Running"
    })


@app.route("/health")
def health():
    return jsonify({
        "status": "healthy"
    }), 200


@app.route("/health-fail")
def health_fail():
    return jsonify({
        "status": "unhealthy"
    }), 500



if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
