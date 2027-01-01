import chess
import chess.engine
from chess_logic import get_game_positions
from pathlib import Path


def analyze_position(position, engine):

    info = engine.analyse(
    position,
    chess.engine.Limit(depth=12),
    )

    white_score = info["score"].white()

    if white_score.is_mate():
        n = white_score.mate()

        if n>0:
            print(f"Mate in {n} for white.")

        elif n<0:
            print(f"Mate in {-n} for black.")

        else:
            print("There is already a mate.")

    else:
        score = white_score.score() / 100
        print(f"Position evaluation: {score:+.2f}")

    if not info.get("pv"):
        print("No best move available.")

    else:
        best_move = info["pv"][0]
        print(f"Best move: {best_move.uci()}")

    return info


def normalize_score(white_score):
    return white_score.score(mate_score=100000) / 100


def analyze_candidate_moves(position, engine):
    info = engine.analyse(
        position,
        chess.engine.Limit(depth=12),
        multipv=3,
    )

    three_best_moves = []

    for i in range(len(info)):
        if not info[i].get("pv"):
            continue

        move = info[i]["pv"][0]
        moves = {"move": None, "score": None,
                 "is_mate": False, "line": None}

        moves["move"] = move.uci()
        moves["line"] = [move.uci() for move in info[i]["pv"]]

        white_score = info[i]["score"].white()

        score = normalize_score(white_score)

        if white_score.is_mate():
            moves["is_mate"] = True
            n = white_score.mate()

            if n > 0:
                print(f"Mate in {n} for white.")

            elif n < 0:
                print(f"Mate in {-n} for black.")

            else:
                print("There is already a mate.")

        else:
            print(f"Position evaluation: {score:+.2f}")
        moves["score"] = score
        three_best_moves.append(moves)

    return three_best_moves


def calculate_eval_loss(before_score, after_score, player_color):

    if player_color == chess.WHITE and before_score > after_score:
        eval_score = before_score - after_score

    elif player_color == chess.BLACK and after_score > before_score:
        eval_score = after_score - before_score

    else:
        eval_score = 0.0

    return eval_score


def classify_move(eval_loss):

    if eval_loss <= 0.20:
        return "Good"

    elif eval_loss <= 0.50:
        return "Inaccuracy"

    elif eval_loss <= 1.0:
        return "Mistake"

    else:
        return "Blunder"


def find_blunders(move_results,player):
    blunders = []
    for data in move_results:
        if data["category"] == "Blunder" and data["player"] == player:
            blunders.append(data)
    return blunders


def calculate_acpl(move_results, player):
    total_loss = 0
    move_count = 0

    for move_result in move_results:
        if (move_result["player"] == player
                and move_result["before_is_mate"] is False
                and move_result["after_is_mate"] is False) :
            move_count+=1
            total_loss += move_result["eval_loss"]

    if move_count == 0:
        return None

    return total_loss / move_count * 100


def calculate_candidate_gap(candidate_moves):

    if len(candidate_moves) >= 2:

        if candidate_moves[0]["is_mate"] or candidate_moves[1]["is_mate"]:
            return None

        absolute_value = abs(candidate_moves[0]["score"]
                        - candidate_moves[1]["score"])
        return absolute_value

    else:
        return None


def analyze_game(game):
    positions = get_game_positions(game)
    engine_path = (Path(__file__).resolve().parent /
                   "engines" /
                   "stockfish" /
                   "stockfish-windows-x86-64-universal.exe")

    engine = chess.engine.SimpleEngine.popen_uci(str(engine_path))
    evaluations = []

    mate_flags = []

    best_moves = []

    moves = [move for move in game.mainline_moves()]
    move_results = []
    try:
        for position in positions:
            evaluation = analyze_position(position, engine)

            if not evaluation.get("pv"):
                best_moves.append(None)

            else:
                best_moves.append(evaluation["pv"][0].uci())

            white_score = evaluation["score"].white()

            evaluations.append(normalize_score(white_score))
            mate_flags.append(white_score.is_mate())

        statistics = {
            "White": {
                "Good": 0,
                "Inaccuracy": 0,
                "Mistake": 0,
                "Blunder": 0
            },
            "Black": {
                "Good": 0,
                "Inaccuracy": 0,
                "Mistake": 0,
                "Blunder": 0
            }
        }

        for i in range(len(positions) - 1):
            before_position = positions[i]

            before_score = evaluations[i]
            after_score = evaluations[i+1]

            player_color = before_position.turn

            if player_color == chess.WHITE:
                player = "White"
            else:
                player = "Black"

            eval_loss = calculate_eval_loss(before_score,
                                            after_score,
                                            player_color)

            category = classify_move(eval_loss)
            statistics[player][category] += 1

            move_data = {"move_number": i + 1,
                         "move": moves[i].uci(),
                         "player": player,
                         "category": category,
                         "before_score": before_score,
                         "after_score": after_score,
                         "eval_loss": eval_loss,
                         "fen": before_position.fen(),
                         "best_move": best_moves[i],
                         "before_is_mate": mate_flags[i],
                         "after_is_mate": mate_flags[i+1]
                         }
            move_results.append(move_data)

            print(f"Move {i+1} | "
                  f"Evaluation loss: {eval_loss:.2f} | "
                  f"Category: {category}")

        for player, player_stats in statistics.items():

            print(f"\n{player}: ")

            for key, value in player_stats.items():
                print(f" {key}: {value}")

    finally:
        engine.quit()

    final_statistics = {
        "moves": move_results,
        "statistics": statistics
    }
    return final_statistics