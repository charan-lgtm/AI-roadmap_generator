from flask import Flask, render_template, request, redirect
from flask_sqlalchemy import SQLAlchemy
import requests
import os
from dotenv import load_dotenv


app = Flask(__name__)
load_dotenv()

app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///uploads.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)


class Roadmap(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    goal = db.Column(db.String(255), nullable=False)
    level = db.Column(db.String(255))
    study_time = db.Column(db.String(100))
    duration = db.Column(db.String(255))

    tasks = db.relationship("Task", backref="roadmap", lazy=True)


class Task(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    week = db.Column(db.String(50))
    title = db.Column(db.String(255))
    completed = db.Column(db.Boolean, default=False)

    roadmap_id = db.Column(db.Integer, db.ForeignKey('roadmap.id'))

def get_output(roadmap):
    OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")

    url = "https://openrouter.ai/api/v1/chat/completions"

    prompt = f"""
Create a learning roadmap.

Goal: {roadmap.goal}
Level: {roadmap.level}
Daily Study Time: {roadmap.study_time}
Duration: {roadmap.duration}

Return format:
Week 1: ...
Week 2: ...
"""

    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json"
    }

    payload = {
        "model": "openai/gpt-4o-mini",
        "messages": [
            {"role": "user", "content": prompt}
        ]
    }

    response = requests.post(url, headers=headers, json=payload)
    result = response.json()

    content = result["choices"][0]["message"]["content"]

    lines = content.split("\n")

    for line in lines:
        if ":" not in line:
            continue

        week, title = line.split(":", 1)

        task = Task(
            week=week.strip(),
            title=title.strip(),
            roadmap_id=roadmap.id
        )

        db.session.add(task)

    db.session.commit()

    return roadmap.id

# Home Route
@app.route("/")
def home():
    return render_template("index.html")

@app.route("/roadmap_generator", methods=["POST"])
def roadmap_generator():

    data = request.form['about']
    lines = data.split("\n")

    roadmap = Roadmap(
        goal=lines[0].strip(),
        level=lines[1].strip(),
        study_time=lines[2].strip(),
        duration=lines[3].strip()
    )

    db.session.add(roadmap)
    db.session.commit()

    get_output(roadmap)

    return redirect(f"/dashboard/{roadmap.id}")
    
@app.route("/dashboard/<int:roadmap_id>")
def dashboard(roadmap_id):

    roadmap = Roadmap.query.get(roadmap_id)
    tasks = Task.query.filter_by(roadmap_id=roadmap_id).all()
    total_tasks = len(tasks)
    completed_tasks = len([t for t in tasks if t.completed])

    progress = 0
    if total_tasks > 0:
        progress = (completed_tasks / total_tasks) * 100

    return render_template(
        "dashboard.html",
        roadmap=roadmap,
        tasks=tasks,
        progress=progress
    )

@app.route("/complete/<int:task_id>")
def complete_task(task_id):

    task = Task.query.get(task_id)
    task.completed = True

    db.session.commit()

    return redirect(request.referrer)

@app.route("/history")
def history():

    roadmaps = Roadmap.query.all()

    return render_template(
        "history.html",
        roadmaps=roadmaps
    )

@app.route("/delete/<int:roadmap_id>")
def delete_roadmap(roadmap_id):

    roadmap = Roadmap.query.get(roadmap_id)

    tasks = Task.query.filter_by(
        roadmap_id=roadmap.id
    ).all()

    for task in tasks:
        db.session.delete(task)

    db.session.delete(roadmap)

    db.session.commit()

    return redirect("/history")


if __name__ == "__main__":#acts as as gatekeeper that allows code to execute when script is run directly
    with app.app_context():
        db.create_all() 
 
    #Typically used to launch a flask web application with specific network and debugging settings
    app.run(host="0.0.0.0", port=10000, debug=True)

