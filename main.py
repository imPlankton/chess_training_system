import chess
import chess.pgn
import chess.engine
import database

def play_game():
    board = chess.Board()
    game = chess.pgn.Game()
    node = game
    game.headers["Event"] = "Casual game"

    while True:

        try:

            print(board)
            print([move.uci() for move in board.legal_moves])
            user_move = input("UCI Move(from which cell to which cell like e2e4): ")

            if user_move=='q':
                print("Your game remains unfinished.")
                break

            move = chess.Move.from_uci(user_move)

            if board.is_legal(move):
                board.push(move)

            else:
                print("Invalid Move")
                continue

            node = node.add_variation(move)

            outcome = board.outcome(claim_draw=True)

            if outcome:

                game.headers["Result"] = outcome.result()
                print("Game over!")

                if outcome.winner is True:
                    winner = "White"

                elif outcome.winner is False:
                    winner = "Black"

                else:
                    winner = "Draw"

                if winner == "Draw":
                    print("Draw!")

                else:
                    print("Winner:", winner)

                print("Reason:", outcome.termination)
                print(game)
                break

        except AssertionError:
            print("Invalid Move")
        except chess.InvalidMoveError:
            print("Please enter a valid move!")
        except ValueError:
            print("Please enter a valid move.")
    return game


def save_game(game):
    with open("game.pgn", "w", encoding="utf-8") as file:
        exporter = chess.pgn.FileExporter(file)
        game.accept(exporter)


def load_game():
    with open("game.pgn", "r", encoding="utf-8") as file:
        first_game = chess.pgn.read_game(file)
    return first_game


def show_game_moves(game):
    for i, move in enumerate(game.mainline_moves(), start=1):
        print(f"{i}. {move.uci()}")


def replay_game(game):
    replay_board = game.board()
    for move in game.mainline_moves():
        replay_board.push(move)
        print(replay_board,'\n')


def get_game_positions(game):
    board = game.board()
    positions = [board.copy()]

    for move in game.mainline_moves():
        board.push(move)
        positions.append(board.copy())

    return positions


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


def calculate_task_difficulty(task):
    difficulty_score = 0
    legal_moves = task["legal_moves_count"]
    solution_line = task["solution_line"][::2]
    candidate_gap = task["candidate_gap"]

    if 1 <= legal_moves <= 10:
        difficulty_score += 1
    elif 10 < legal_moves <= 25:
        difficulty_score += 2
    else:
        difficulty_score += 3

    difficulty_score += min(len(solution_line), 4)

    if candidate_gap is None:
        pass
    elif 0 <= candidate_gap <= 0.30:
        difficulty_score += 3
    elif candidate_gap <= 1.0:
        difficulty_score += 2
    else:
        difficulty_score += 1

    return difficulty_score


def classify_task_difficulty(difficulty_score):
    if difficulty_score <= 4:
        return "Easy"
    elif difficulty_score <= 7:
        return "Medium"
    else:
        return "Hard"


def generate_training_tasks(move_results, player, engine):
    tasks = []

    blunders = find_blunders(move_results, player)

    for blunder in blunders:

        if not blunder["best_move"]:
            continue

        else:
            board = chess.Board(blunder["fen"])

            candidate_moves = analyze_candidate_moves(board, engine)
            if candidate_moves:
                candidate_gap = calculate_candidate_gap(candidate_moves)
                best_line = candidate_moves[0]["line"]
                if len(best_line) >= 3:
                    best_line = best_line[:3]
                else:
                    best_line = best_line[:1]

                training_task = {
                        "fen": blunder["fen"],
                        "solution": candidate_moves[0]["move"],
                        "solution_line": best_line,
                        "wrong_move": blunder["move"],
                        "player": blunder["player"],
                        "eval_loss": blunder["eval_loss"],
                        "solved": False,
                        "attempts": 0,
                        "failed_attempts": 0,
                        "legal_moves_count": board.legal_moves.count(),
                        "difficulty": None,
                        "difficulty_level": None,
                        "candidate_moves": candidate_moves,
                        "candidate_gap": candidate_gap,
                }
                difficulty = calculate_task_difficulty(training_task)
                training_task["difficulty"] = difficulty
                difficulty_level = classify_task_difficulty(difficulty)
                training_task["difficulty_level"] = difficulty_level
                tasks.append(training_task)

    return tasks


def solve_training_task(task):

    fen = task["fen"]
    board = chess.Board(fen)
    player = task["player"]
    print(board)
    print(f"Find the best move for {player}.")

    solution_line = task["solution_line"]
    current_index = 0

    while True:

        move = input("What do you think is the best move here: ")

        if move == 'q':
            print("Goodbye!")
            break

        try:
            move = chess.Move.from_uci(move)

        except ValueError:
            print("Invalid move.")
            continue

        if not board.is_legal(move):
            print("Illegal move.")
            continue

        task["attempts"] += 1

        if move.uci() == solution_line[current_index]:
            board.push(move)
            current_index += 1
            print("Correct move!")
            if current_index == len(solution_line):
                print("Task solved. Good job!")
                task["solved"] = True
                break

            next_move = solution_line[current_index]
            next_move = chess.Move.from_uci(next_move)

            if not board.is_legal(next_move):
                print("Illegal move.")
                break

            board.push(next_move)
            print(next_move)
            print(board)
            current_index += 1


        else:
            print("Incorrect move. Try again.")
            task["failed_attempts"] += 1


def calculate_training_statistics(tasks):
    statistics = {
        "total_tasks": len(tasks),
        "solved_tasks": 0,
        "total_attempts": 0,
        "failed_attempts": 0,
        "success_rate": None
        }

    for task in tasks:
        if task["solved"]:
            statistics["solved_tasks"] += 1
        statistics["total_attempts"] += task["attempts"]
        statistics["failed_attempts"] += task["failed_attempts"]
    if statistics["total_attempts"] > 0:
        statistics["success_rate"] = (
            (statistics["total_attempts"] - statistics["failed_attempts"])
            / statistics["total_attempts"]) * 100

    return statistics


def calculate_historical_statistics(user_id):
    history = database.get_user_training_results(user_id)
    statistics = calculate_training_statistics(history)
    return statistics


def recommend_difficulty(statistics):
    if statistics["total_attempts"] < 5:
        recommended_difficulty = "Medium"
    elif statistics["success_rate"] < 50:
        recommended_difficulty = "Easy"
    elif statistics["success_rate"] < 80:
        recommended_difficulty = "Medium"
    else:
        recommended_difficulty = "Hard"
    return recommended_difficulty


def select_next_task(tasks, recommended_difficulty):
    available_tasks = [task for task in tasks if not task["solved"]]

    easy_tasks = [task for task in tasks if not task["solved"]
                    and task["difficulty_level"] == "Easy"]
    hard_tasks = [task for task in tasks if not task["solved"]
                    and task["difficulty_level"] == "Hard"]
    medium_tasks = [task for task in tasks if not task["solved"]
                    and task["difficulty_level"] == "Medium"]

    if not available_tasks:
        return None
    else:
        if recommended_difficulty == "Medium":
            if medium_tasks:
                return medium_tasks[0]
            elif easy_tasks:
                next_task = max(easy_tasks, key=lambda task:
                task["difficulty"])
                return next_task
            else:
                next_task = min(hard_tasks, key=lambda task:
                task["difficulty"])
                return next_task

        elif recommended_difficulty == "Easy":
            if easy_tasks:
                return easy_tasks[0]
            elif medium_tasks:
                next_task = min(medium_tasks, key=lambda task:
                task["difficulty"])
                return next_task
            else:
                next_task = min(hard_tasks, key=lambda task:
                task["difficulty"])
                return next_task

        else:
            if hard_tasks:
                return hard_tasks[0]
            elif medium_tasks:
                next_task = max(medium_tasks, key=lambda task:
                task["difficulty"])
                return next_task
            else:
                next_task = max(easy_tasks, key=lambda task:
                task["difficulty"])
                return next_task


def run_training_session(tasks, user_id):
    while True:
        statistics = calculate_historical_statistics(user_id)
        print(statistics)
        recommended_difficulty = recommend_difficulty(statistics)
        next_task = select_next_task(tasks, recommended_difficulty)
        if not next_task:
            print("No more tasks available.")
            break
        print(f"Your recommended difficulty is {recommended_difficulty}")
        print(f"Task difficulty: {next_task['difficulty_level']} "
              f"({next_task['difficulty']})")

        solve_training_task(next_task)

        if next_task["attempts"] > 0:
            result_id = database.save_training_result(user_id, next_task)
            print(result_id)

        if not next_task["solved"]:
            print("Training session ended.")
            break

    statistics = calculate_training_statistics(tasks)
    print(statistics)
    print(calculate_historical_statistics(user_id))


def analyze_game(game):
    positions = get_game_positions(game)
    engine = chess.engine.SimpleEngine.popen_uci(
        "engines/stockfish/stockfish-windows-x86-64-universal.exe"
    )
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

    return move_results

if __name__ == "__main__":
    database.initialize_database()
    while True:
        username = input("What is your username: ")
        username = username.strip()
        if not username:
            print("Please enter a username")
            continue
        else:
            user_id = database.get_or_create_user(username)
            print(f"Welcome {username}!")
            break

    loaded_game = load_game()
    if loaded_game is None:
        print("No game found.")
        exit()
    while True:
        player_color = input("Which color did you play? (White/Black): ")
        player_color = player_color.strip().capitalize()
        if player_color in ("White", "Black"):
            break
        else:
            print("Please enter a valid color.")
            continue

    game_id = database.save_game_to_db(user_id, loaded_game, player_color)
    print(f"Saved game ID: {game_id}")

    results = analyze_game(loaded_game)

    white_blunders = find_blunders(results, "White")
    black_blunders = find_blunders(results, "Black")

    print(white_blunders)
    print(black_blunders)

    white_acpl = calculate_acpl(results, "White")
    black_acpl = calculate_acpl(results, "Black")

    if white_acpl is not None:
        print(f"White ACPL: {white_acpl:.2f}")
    else:
        print("White ACPL: N/A")

    if black_acpl is not None:
        print(f"Black ACPL: {black_acpl:.2f}")
    else:
        print("Black ACPL: N/A")

    with chess.engine.SimpleEngine.popen_uci(
            "engines/stockfish/stockfish-windows-x86-64-universal.exe"
    ) as engine:

        tasks = generate_training_tasks(results, player_color, engine)

    for task in tasks:
        database.save_training_task(game_id, task)

    print(f"Saved tasks: {len(tasks)}")
    loaded_tasks = database.load_training_tasks(game_id)
    print(f"Loaded tasks: {len(loaded_tasks)}")

    for loaded_task in loaded_tasks:
        print(f"ID {loaded_task["id"]}")
        print(f"Difficulty {loaded_task["difficulty"]}")

    run_training_session(loaded_tasks, user_id)
    training_history = database.get_user_training_results(user_id)
    for train in training_history:
        print(train)