import chess.engine
import database
from chess_logic import (
    load_game
)
from analysis import(
    find_blunders,
    calculate_acpl,
    analyze_game
)
from training import (
    generate_training_tasks,
    run_training_session
)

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