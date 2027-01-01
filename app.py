from flask import (Flask, render_template,
                   request, session,
                   redirect, url_for)
from database import (get_or_create_user,
                      initialize_database,
                      save_game_to_db,
                      get_user_games,
                      load_game_from_db)
from analysis import(analyze_game,
                     find_blunders,
                     calculate_acpl)
from training import calculate_historical_statistics
import chess
import chess.svg
import chess.pgn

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

    pgn_game = chess.pgn.Game.from_board(board)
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


@app.route("/save_game", methods=["POST"])
def save_game():
    user_id = session.get("user_id")

    if user_id is None:
        return redirect(url_for("home"))

    moves = session.get("moves", [])

    if not moves:
        return redirect(url_for("play"))

    board = chess.Board()
    for move in moves:
        board.push_uci(move)

    pgn_game = chess.pgn.Game.from_board(board)
    save_game_to_db(user_id, pgn_game, "Both")
    return redirect(url_for("play"))


@app.route("/history")
def history():
    user_id = session.get("user_id")
    if user_id is None:
        return redirect(url_for("home"))
    games = get_user_games(user_id)

    return render_template("history.html",games=games)


@app.route("/game/<int:game_id>")
def view_game(game_id):
    user_id = session.get("user_id")

    if user_id is None:
        return redirect(url_for("home"))

    games = get_user_games(user_id)

    for game in games:
        if game["id"] == game_id:

            saved_game = load_game_from_db(game_id)
            move_number = request.args.get("move", default=0, type=int)
            all_moves = list(saved_game.mainline_moves())
            board = saved_game.board()

            if move_number<0 or move_number>len(all_moves):
                return "There is an error", 404

            for move in all_moves[:move_number]:
                board.push(move)

            moves_san = []
            notation_board = saved_game.board()
            move_pairs = []

            for move in all_moves:
                san = notation_board.san(move)
                moves_san.append(san)
                notation_board.push(move)

            for i in range(0, len(moves_san), 2):
                full_move_number = i // 2 + 1

                white_move = moves_san[i]
                white_ply = i + 1

                if i + 1 < len(moves_san):
                    black_move = moves_san[i + 1]
                    black_ply = i + 2
                else:
                    black_move = None
                    black_ply = None

                move_pairs.append((
                    full_move_number,
                    white_move,
                    white_ply,
                    black_move,
                    black_ply
                ))


            image = chess.svg.board(board, size=400)

            return render_template("view_game.html",
                                   image=image,
                                   game_id=game_id,
                                   move_number=move_number,
                                   total_moves=len(all_moves),
                                   moves_san=moves_san,
                                   move_pairs=move_pairs)

    return "Game not found", 404


@app.route("/analyze/<int:game_id>", methods=["POST"])
def analyze_saved_game(game_id):
    user_id = session.get("user_id")

    if user_id is None:
        return redirect(url_for("home"))

    games = get_user_games(user_id)

    if not any(game["id"] == game_id for game in games):
        return "Game not found", 404

    saved_game = load_game_from_db(game_id)

    if saved_game is None:
        return "Game not found", 404

    analysis_results = analyze_game(saved_game)

    move_results = analysis_results["moves"]
    statistics = analysis_results["statistics"]

    white_acpl = calculate_acpl(move_results, "White")
    black_acpl = calculate_acpl(move_results, "Black")

    white_blunders = find_blunders(move_results, "White")
    black_blunders = find_blunders(move_results, "Black")

    return render_template("analysis.html",
                           game_id=game_id,
                           statistics=statistics,
                           white_acpl=white_acpl,
                           black_acpl=black_acpl,
                           white_blunders=white_blunders,
                           black_blunders=black_blunders,
                           move_results=move_results)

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