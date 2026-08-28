import os
import random
import pygame
import sqlite3
from sqlalchemy import (
    create_engine,
    Column,
    Integer,
    String,
    Boolean,
    DateTime,
    ForeignKey,
)
from sqlalchemy.orm import sessionmaker, declarative_base, relationship
from datetime import datetime
import numpy as np

# Initialize Pygame
pygame.init()

# Constants
IMAGE_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "photos")
WINDOW_WIDTH = 800
WINDOW_HEIGHT = 600
BUTTON_WIDTH = 200
BUTTON_HEIGHT = 50
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
GREEN = (0, 255, 0)
RED = (255, 0, 0)

# Set up the database using SQLAlchemy
Base = declarative_base()


class Student(Base):
    __tablename__ = "students"
    id = Column(Integer, primary_key=True, autoincrement=True)
    student_id = Column(String, unique=True)
    first_name = Column(String)
    last_name = Column(String)
    nickname = Column(String, nullable=True)
    photo_filename = Column(String)
    correct_guesses = Column(Integer, default=0)
    incorrect_guesses = Column(Integer, default=0)
    last_seen = Column(DateTime)


class Play(Base):
    __tablename__ = "plays"
    id = Column(Integer, primary_key=True, autoincrement=True)
    start_time = Column(DateTime, default=datetime.now)
    end_time = Column(DateTime, nullable=True)


class PlayAttempt(Base):
    __tablename__ = "play_attempts"
    id = Column(Integer, primary_key=True, autoincrement=True)
    play_id = Column(Integer, ForeignKey("plays.id"))
    student_id = Column(Integer, ForeignKey("students.id"))
    timestamp = Column(DateTime, default=datetime.now)
    correct = Column(Boolean)

    play = relationship("Play")
    student = relationship("Student")


# Set up SQLite database
engine = create_engine("sqlite:///students.db")
Base.metadata.create_all(engine)
Session = sessionmaker(bind=engine)
session = Session()


# Helper function to parse student name and ID from filename
def parse_filename(filename):
    name_id, _ = filename.split(".")[0].split("_ID_")
    first_name, last_name = name_id.split("_")
    student_id = filename.split("_")[-1].split(".")[0]
    return first_name, last_name, student_id


# Load student data into the database if not already present
def load_students():
    found_students = False
    for filename in os.listdir(IMAGE_FOLDER):
        if filename.endswith(".png"):
            found_students = True
            first_name, last_name, student_id = parse_filename(filename)
            if not session.query(Student).filter_by(student_id=student_id).first():
                new_student = Student(
                    student_id=student_id,
                    first_name=first_name,
                    last_name=last_name,
                    photo_filename=filename,
                    last_seen=datetime.now(),
                )
                session.add(new_student)
                session.commit()
    if(not found_students):
        raise FileNotFoundError("no students found in photos/ directory")


# Pygame UI Functions
def draw_button(screen, x, y, text, color):
    font = pygame.font.SysFont(None, 36)
    button_rect = pygame.Rect(x, y, BUTTON_WIDTH, BUTTON_HEIGHT)
    pygame.draw.rect(screen, color, button_rect)
    text_surface = font.render(text, True, BLACK)
    screen.blit(text_surface, (x + 20, y + 10))
    return button_rect


# Function to record play attempts
def record_play_attempt(play_id, student, correct):
    attempt = PlayAttempt(play_id=play_id, student_id=student.id, correct=correct)
    session.add(attempt)
    session.commit()


# Function to summarize statistics at the end of a play
def show_summary_statistics(play_id):
    play_attempts = session.query(PlayAttempt).filter_by(play_id=play_id).all()
    correct_count = sum(1 for attempt in play_attempts if attempt.correct)
    total_count = len(play_attempts)

    print(
        f"Summary of this play: {correct_count} correct out of {total_count} attempts."
    )

    # Compare with previous plays
    previous_plays = session.query(Play).filter(Play.id < play_id).all()
    if previous_plays:
        print(f"\nComparing with {len(previous_plays)} previous play(s):")
        for prev_play in previous_plays:
            prev_attempts = (
                session.query(PlayAttempt).filter_by(play_id=prev_play.id).all()
            )
            prev_correct = sum(1 for attempt in prev_attempts if attempt.correct)
            prev_total = len(prev_attempts)
            print(f"Play {prev_play.id}: {prev_correct}/{prev_total} correct")

    # Identify students you got wrong most often
    student_stats = (
        session.query(Student, PlayAttempt.correct, PlayAttempt.id)
        .join(PlayAttempt)
        .all()
    )
    wrong_students = {}
    for student, correct, _ in student_stats:
        if not correct:
            wrong_students[student.student_id] = (
                wrong_students.get(student.student_id, 0) + 1
            )

    if wrong_students:
        print("\nStudents you are getting wrong most often:")
        for student_id, wrong_count in sorted(
            wrong_students.items(), key=lambda x: x[1], reverse=True
        ):
            student = session.query(Student).filter_by(student_id=student_id).first()
            print(
                f"{student.first_name} {student.last_name} (ID: {student.student_id}): {wrong_count} wrong attempts"
            )


# Main function to run the flashcard app
def flashcard_app():
    # Create a new play session
    current_play = Play()
    session.add(current_play)
    session.commit()

    # Set up window
    screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
    pygame.display.set_caption("Student Flashcard App")

    # Load student data from the database
    students = session.query(Student).all()

    # Create a list to store weights based on past performance
    weights = []

    # For each student, calculate how many times they were incorrect in the last 10 plays
    for student in students:
        # Get the last 10 attempts for the student
        attempts = (
            session.query(PlayAttempt)
            .filter_by(student_id=student.id)
            .order_by(PlayAttempt.timestamp.desc())
            .limit(10)
            .all()
        )

        # Count incorrect attempts
        incorrect_count = sum(1 for attempt in attempts if not attempt.correct)

        # Assign a weight based on the incorrect count
        # More incorrect attempts = higher weight
        weight = (
            incorrect_count + 1
        )  # +1 to ensure even students with 0 incorrect attempts still have a chance
        weights.append(weight)

    # Use numpy's random.choice to select 10 students with weights
    assert len(students) > 0, "There are no students in the Database"


    selected_students = np.random.choice(
        students, size=10, replace=False, p=np.array(weights) / sum(weights)
    )
    selected_students = selected_students.tolist()
    # Shuffle the selected students to randomize their order
    random.shuffle(selected_students)

    current_student = None
    reveal_name = False
    correct_button = None
    wrong_button = None
    run_app = True
    correct_count = 0
    total_count = 0

    while run_app and (selected_students or current_student):
        screen.fill(WHITE)

        # Get the current student
        if not current_student:
            current_student = selected_students.pop()
            total_count += 1

        # Load and display student image based on the saved photo filename
        image_path = os.path.join(IMAGE_FOLDER, current_student.photo_filename)
        img = pygame.image.load(image_path)
        img = pygame.transform.scale(img, (400, 400))
        screen.blit(img, ((WINDOW_WIDTH - 400) // 2, 50))

        # Draw reveal name button
        reveal_button = draw_button(
            screen, (WINDOW_WIDTH - BUTTON_WIDTH) // 2, 500, "Reveal Name", GREEN
        )

        if reveal_name:
            font = pygame.font.SysFont(None, 48)
            if current_student.nickname:
                name_text = f"{current_student.nickname} ({current_student.first_name} {current_student.last_name})"
            else:
                name_text = f"{current_student.first_name} {current_student.last_name}"
            name_surface = font.render(name_text, True, BLACK)
            screen.blit(
                name_surface, ((WINDOW_WIDTH - name_surface.get_width()) // 2, 460)
            )

            # Draw right and wrong buttons
            correct_button = draw_button(
                screen, (WINDOW_WIDTH // 4) - BUTTON_WIDTH // 2, 550, "Correct", GREEN
            )
            wrong_button = draw_button(
                screen, (WINDOW_WIDTH * 3 // 4) - BUTTON_WIDTH // 2, 550, "Wrong", RED
            )

        # Event handling
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                run_app = False
            elif (
                event.type == pygame.MOUSEBUTTONDOWN and event.button == 1
            ):  # Left click
                if reveal_button.collidepoint(event.pos):
                    reveal_name = True
                if (
                    reveal_name
                    and correct_button
                    and correct_button.collidepoint(event.pos)
                ):
                    current_student.correct_guesses += 1
                    current_student.last_seen = datetime.now()
                    session.commit()
                    record_play_attempt(current_play.id, current_student, True)
                    correct_count += 1
                    reveal_name = False
                    current_student = None
                elif (
                    reveal_name
                    and wrong_button
                    and wrong_button.collidepoint(event.pos)
                ):
                    current_student.incorrect_guesses += 1
                    current_student.last_seen = datetime.now()
                    session.commit()
                    record_play_attempt(current_play.id, current_student, False)
                    reveal_name = False
                    current_student = None

        pygame.display.flip()

    # End the play session
    current_play.end_time = datetime.now()
    session.commit()

    # Show summary statistics
    show_summary_statistics(current_play.id)

    pygame.quit()


# Load students and start the flashcard app
load_students()
flashcard_app()
