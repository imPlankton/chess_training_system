from flask import Flask

app = Flask(__name__)

@app.route("/")
def home():
    return "Welcome to Chess Training System!"


@app.route("/play")
def play():
    return "Play Chess"


@app.route("/analysis")
def analysis():
    return "Game analysis"


@app.route("/training")
def training():
    return "Training tasks"


@app.route("/profile")
def profile():
    return "User profile"


if __name__ == "__main__":
    app.run(debug=True)