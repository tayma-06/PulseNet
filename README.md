# PulseNet

## Video Demonstration
**URL:** https://youtu.be/hQUm7BqpXnc

## Description

PulseNet is a command line interface based social media analytics engine built entirely in Python. The primary goal behind this project was to simulate the complex backend operations of a social media platform and to understand how different data structures can be applied to solve specific real-world analytical problems in a simplified program.

At its core, PulseNet allows users to create accounts, publish posts containing hashtags, follow other users to curate a feed, and share content across the network. However, what sets PulseNet apart is its built-in analytics suite. Rather than storing data, the application parses and organizes it using data structures to provide insights, such as trending topics, the viral spread of a specific post, and time-bound queries.

### Core Features and Design Choices

Designing PulseNet required careful consideration of time complexity and efficiency. It contains custom-implemented data structures to manually handle the algorithmic heavy lifting.

The application utilizes a **Command Line Interface (CLI)** to keep the user experience lightweight and focused on the data. Users can interact with the platform through a series of menus to add users, create posts, and run analytical commands. To ensure data is not lost between sessions, PulseNet includes a local serialization system (json) that saves the state of the network to your local machine and reloads it upon the next startup.

Furthermore, a **Undo and Redo** system was implemented to allow users to safely experiment with data manipulation without permanently altering the network's state.

### Data Structures 

To achieve optimal performance for the analytics features, PulseNet relies heavily on several specific data structures:

* **Trie (Prefix Tree):** Used to power the hashtag autocomplete feature. By storing hashtags in a Trie, the program can instantly suggest matching tags as the user types, achieving O(L) time complexity where L is the length of the prefix.
* **Max Heap:** Utilized to constantly monitor and retrieve trending hashtags. Instead of sorting all hashtags every time the user requests the trending page, the Max Heap keeps the most frequently used tags at the top for O(1) retrieval.
* **Segment Tree:** Implemented for time-range post queries. This allows the application to efficiently query the number of posts made within specific time intervals without iterating through the entire history of the platform.
* **Graph and BFS (Breadth-First Search):** When a user shares a post, the spread of that post is mapped as a Graph. BFS is then used to trace the origin and viral path of the post, allowing the user to see exactly who shared it and when.
* **Stack:** The Undo and Redo functionality is powered by Stacks, operating on a Last-In-First-Out (LIFO) principle to easily push and pop state changes.
* **Deque (Double-Ended Queue):** Used for efficiently managing user feeds and storing recent posts, allowing for fast O(1) appends and pops from either end of the feed timeline.

### Project Files

* `project.py`: This is the main driver of the application. It contains the CLI logic, the initialization of the data structures, and the top-level functions required by the CS50P specification. It acts as the controller, bridging the user's input with the backend logic.
* `test_project.py`: A comprehensive suite of unit tests built using `pytest`. It rigorously tests the top-level functions found in `project.py` to ensure that user creation, post generation, and the core analytics functions operate exactly as expected and handle edge cases gracefully.
* `requirements.txt`: Contains the list of external dependencies required to run the project smoothly, notably the `rich` library for terminal formatting and `pytest` for testing.
* `README.md`: This file, serving as the official documentation and architectural overview of the PulseNet project.

## Work Flow

### How to Run

To start the PulseNet application, simply run the main Python file from your terminal:

```bash
python project.py
```

### How to Test

```bash
pytest test_project.py
```

### Requirements

- Python 3
- `rich`
- `pytest`

Install requirements with:

```bash
pip install -r requirements.txt
```
