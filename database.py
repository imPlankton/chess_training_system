import sqlite3
import chess
import chess.pgn
import io
import json

def get_connection():
    sqlite_connection = sqlite3.connect("chess_training.db")
    sqlite_connection.execute("PRAGMA foreign_keys = ON")
    sqlite_connection.row_factory = sqlite3.Row
    return sqlite_connection


def initialize_database():
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT NOT NULL UNIQUE,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS games (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        pgn TEXT NOT NULL,
        player_color TEXT NOT NULL,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users (id)
    )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS training_tasks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        game_id INTEGER NOT NULL,
        fen TEXT NOT NULL,
        solution TEXT NOT NULL,
        solution_line TEXT NOT NULL,
        wrong_move TEXT NOT NULL,
        player TEXT NOT NULL,
        eval_loss REAL NOT NULL,
        legal_moves_count INTEGER NOT NULL,
        difficulty INTEGER NOT NULL,
        difficulty_level TEXT NOT NULL,
        candidate_moves TEXT NOT NULL,
        candidate_gap REAL,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (game_id) REFERENCES games (id)
        )
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS training_results (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        task_id INTEGER NOT NULL,
        user_id INTEGER NOT NULL,
        solved INTEGER NOT NULL DEFAULT 0,
        attempts INTEGER NOT NULL DEFAULT 0,
        failed_attempts INTEGER NOT NULL DEFAULT 0,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (task_id) REFERENCES training_tasks (id),
        FOREIGN KEY (user_id) REFERENCES users (id),
        CHECK (solved IN (0,1)),
        CHECK (attempts >= 0),
        CHECK (failed_attempts >= 0),
        CHECK (failed_attempts <= attempts)
        )
    """)

    connection.commit()
    connection.close()


def create_user(username):
    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute("""
        INSERT INTO users (username)
        VALUES (?)
    """, (username,))
    user_id = cursor.lastrowid
    connection.commit()
    connection.close()
    return user_id


def get_user_by_username(username):
    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute("""
        SELECT id,username,created_at FROM users WHERE username = ?
        """, (username,))
    user = cursor.fetchone()
    connection.close()
    return user


def get_or_create_user(username):
    user = get_user_by_username(username)

    if not user:
        user_id = create_user(username)
        return user_id

    else:
        user_id = user[0]
        return user_id


def save_game_to_db(user_id, game, player_color):
    pgn = str(game)
    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute("""
        INSERT INTO games (user_id, pgn, player_color) VALUES (?, ?, ?)
    """, (user_id, pgn, player_color))
    game_id = cursor.lastrowid
    connection.commit()
    connection.close()
    return game_id


def load_game_from_db(game_id):
    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute("""
        SELECT pgn FROM games WHERE id = ?
        """, (game_id,))
    game = cursor.fetchone()
    connection.close()
    if not game:
        return None

    else:
        game = chess.pgn.read_game(io.StringIO(game[0]))
        return game


def get_user_games(user_id):
    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute("""
        SELECT id, pgn, player_color, created_at 
        FROM games
        WHERE user_id = ?
        ORDER BY id DESC
        """, (user_id,))
    games = cursor.fetchall()
    connection.close()
    return games


def save_training_task(game_id, task):
    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute("""
            INSERT INTO training_tasks (game_id, fen, 
                                        solution, solution_line,
                                        wrong_move, player,
                                        eval_loss, legal_moves_count,
                                        difficulty, difficulty_level,
                                        candidate_moves, candidate_gap) 
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (game_id, task["fen"],
              task["solution"], json.dumps(task["solution_line"]),
              task["wrong_move"], task["player"],
              task["eval_loss"], task["legal_moves_count"],
              task["difficulty"], task["difficulty_level"],
              json.dumps(task["candidate_moves"]), task["candidate_gap"] ))
    task_id = cursor.lastrowid
    connection.commit()
    connection.close()
    return task_id


def load_training_tasks(game_id):
    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute("""
        SELECT * FROM training_tasks 
        WHERE game_id = ? ORDER BY id ASC
        """, (game_id,))
    training_tasks = cursor.fetchall()
    connection.close()
    tasks = []

    for training_task in training_tasks:
        training_task = dict(training_task)
        training_task["solution_line"] = (
            json.loads(training_task["solution_line"]))
        training_task["candidate_moves"] = (
            json.loads(training_task["candidate_moves"]))
        training_task["solved"] = False
        training_task["attempts"] = 0
        training_task["failed_attempts"] = 0
        tasks.append(training_task)

    return tasks


def save_training_result(user_id, task):
    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute("""
        INSERT INTO training_results (task_id, user_id, 
        solved, attempts, failed_attempts) VALUES (?, ?, ?, ?, ?)
    """, (task["id"], user_id, int(task["solved"]),
          task["attempts"], task["failed_attempts"]))
    result_id = cursor.lastrowid
    connection.commit()
    connection.close()
    return result_id


def get_user_training_results(user_id):
    connection = get_connection()
    cursor = connection.cursor()
    cursor.execute("""
        SELECT * FROM training_results WHERE user_id = ? ORDER BY id DESC
        """, (user_id,))
    training_results = cursor.fetchall()
    connection.close()
    results = []

    for training_result in training_results:
        training_result = dict(training_result)
        training_result["solved"] = bool(training_result["solved"])
        results.append(training_result)

    return results


if __name__ == "__main__":
    initialize_database()

    user_id = get_or_create_user("Tim")

    game = chess.pgn.Game()
    node = game.add_variation(chess.Move.from_uci("e2e4"))
    node = node.add_variation(chess.Move.from_uci("e7e5"))

    game_id = save_game_to_db(user_id, game, "White")
    print(f"Saved game ID: {game_id}")
    loaded_game = load_game_from_db(game_id)
    print(loaded_game)

    print(load_game_from_db(-1))
    print(get_user_games(user_id))

    alex_id = get_or_create_user("Alex")
    print(get_user_games(alex_id))

    test_task = {
        "fen": chess.STARTING_FEN,
        "solution": "e2e4",
        "solution_line": ["e2e4", "e7e5", "g1f3"],
        "wrong_move": "a2a3",
        "player": "White",
        "eval_loss": 1.5,
        "legal_moves_count": 20,
        "difficulty": 6,
        "difficulty_level": "Medium",
        "candidate_moves": [
            {
                "move": "e2e4",
                "score": 0.3,
                "is_mate": False,
                "line": ["e2e4", "e7e5", "g1f3"]
            }
        ],
        "candidate_gap": None
    }

    task_id = save_training_task(game_id, test_task)
    print(f"Saved task ID: {task_id}")

    loaded_tasks = load_training_tasks(game_id)

    print(loaded_tasks)
    print(type(loaded_tasks[0]["solution_line"]))
    print(type(loaded_tasks[0]["candidate_moves"]))
    print(loaded_tasks[0]["candidate_gap"])

    task = loaded_tasks[0]

    task["solved"] = True
    task["attempts"] = 5
    task["failed_attempts"] = 3

    print(save_training_result(user_id, task))

    task["attempts"] = 2
    task["failed_attempts"] = 0

    print(save_training_result(user_id, task))

    print(get_user_training_results(user_id))