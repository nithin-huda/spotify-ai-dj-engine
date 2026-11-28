const inputBox = document.getElementById("input-box");
const listContainer = document.getElementById("list-container");
const addBtn = document.getElementById("add-btn");

function addTask() {
    if (inputBox.value.trim() === '') {
        alert("You must write something!");
        return;
    }

    let li = document.createElement("li");
    li.classList.add("animate-in");
    
    li.innerHTML = `
        <div class="task-content">
            <div class="check-icon"></div>
            <span class="task-text">${inputBox.value}</span>
        </div>
        <div class="delete-btn">
            <i class="fas fa-trash"></i>
        </div>
    `;
    
    listContainer.appendChild(li);
    inputBox.value = "";
    saveData();
}

addBtn.addEventListener("click", addTask);

inputBox.addEventListener("keypress", function(e) {
    if (e.key === "Enter") {
        addTask();
    }
});

listContainer.addEventListener("click", function(e) {
    let target = e.target;
    
    // Check if clicked on the delete button or its inner icon
    if (target.classList.contains("delete-btn") || target.closest(".delete-btn")) {
        let li = target.closest("li");
        li.classList.replace("animate-in", "animate-out"); // Just in case it still has animate-in
        if (!li.classList.contains("animate-out")) {
           li.classList.add("animate-out");
        }
        
        // Wait for animation to finish before removing
        setTimeout(() => {
            li.remove();
            saveData();
        }, 300);
    } 
    // Check if clicked on task content or check icon to toggle completion
    else if (target.closest(".task-content")) {
        target.closest("li").classList.toggle("checked");
        saveData();
    }
}, false);

function saveData() {
    localStorage.setItem("todoData", listContainer.innerHTML);
}

function showTask() {
    listContainer.innerHTML = localStorage.getItem("todoData") || "";
    // Remove animation classes from loaded items
    const items = listContainer.querySelectorAll("li");
    items.forEach(item => {
        item.classList.remove("animate-in");
        item.classList.remove("animate-out");
    });
}

showTask();
