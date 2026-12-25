from flask import (Flask, render_template,
                   request, session,
                   redirect, url_for)
from database import (get_or_create_user,
                      initialize_database)
from training import calculate_historical_statistics
import chess
import chess.svg

app = Flask(__name__)
app.secret_key = "temporary-development-key"
@app.route("/", methods=["GET", "POST"])
def home():
    if request.method == "POST":
        username = request.form.get("username","").strip()
        if username:
            user_id = get_or_create_user(username)
            print(username, user_id)
            session["username"] = username
            session["user_id"] = user_id
            return redirect(url_for("profile"))
        else:
            print("Please enter a username")
            return render_template("home.html",
                                   error="Please enter a username")
    return render_template("home.html")


@app.route("/play", methods=["GET", "POST"])
def play():
    moves = session.get("moves", [])
    error = None
    board = chess.Board()

    for move in moves:
        board.push_uci(move)

    if request.method == "POST":
        move = request.form.get("move", "").strip()
        try:
            move = chess.Move.from_uci(move)
            if board.is_legal(move):
                board.push(move)
                moves.append(move.uci())
                session["moves"] = moves
                return redirect(url_for("play"))
            else:
                error = "Please enter a valid move"
        except ValueError:
            error = "Please enter a valid move"

    image = chess.svg.board(board, size=400)
    legal_moves = [move.uci() for move in board.legal_moves]
    return render_template("play.html",
                           image=image,
                           error=error,
                           legal_moves=legal_moves)


@app.route("/new_game", methods=["POST"])
def new_game():
    session.pop("moves", None)
    return redirect(url_for("play"))


@app.route("/analysis")
def analysis():
    return render_template("analysis.html")


@app.route("/training")
def training():
    return render_template("training.html")


@app.route("/profile")
def profile():
    username = session.get("username")
    user_id = session.get("user_id")
    if username and user_id is not None:
        statistics = calculate_historical_statistics(user_id)

        return render_template("profile.html",
                                username = username,
                                stats = statistics)
    else:
        print("Please select a user first.")
        return render_template("home.html",
                               error="Please select a user first")


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("home"))


if __name__ == "__main__":
    initialize_database()
    app.run(debug=True)