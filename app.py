from flask import Flask, render_template, request, redirect, url_for

app = Flask(__name__)

# In-memory storage for todos
todos = []

@app.route('/')
def index():
    return render_template('index.html', todos=todos)

@app.route('/add', methods=['POST'])
def add():
    todo_item = request.form.get('todo')
    if todo_item:
        todos.append({'id': len(todos) + 1, 'task': todo_item, 'completed': False})
    return redirect(url_for('index'))

@app.route('/delete/<int:todo_id>')
def delete(todo_id):
    global todos
    todos = [todo for todo in todos if todo['id'] != todo_id]
    return redirect(url_for('index'))

@app.route('/toggle/<int:todo_id>')
def toggle(todo_id):
    for todo in todos:
        if todo['id'] == todo_id:
            todo['completed'] = not todo['completed']
            break
    return redirect(url_for('index'))

if __name__ == '__main__':
    app.run(debug=True)
