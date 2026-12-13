import chess
from analysis import (
    find_blunders,
    calculate_candidate_gap,
    analyze_candidate_moves
)
import database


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
