let allTasks = [];
let currentView = "overview";
let currentUser = null;

const categories = [
  "Personal",
  "Work",
  "School",
  "Shopping",
  "Health",
  "Other",
];

// Escape HTML
function escapeHTML(value) {
  return String(value ?? "").replace(/[&<>"']/g, function (character) {
    const characters = {
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&#039;",
    };

    return characters[character];
  });
}

// Load logged in user information
async function loadUser() {
  try {
    const response = await fetch("/api/me");

    if (!response.ok) {
      window.location.href = "/login";
      return;
    }

    const user = await response.json();
    currentUser = user;

    const name = user.name || "User";
    const firstName = name.split(" ")[0];
    const initial = firstName.charAt(0).toUpperCase();

    document.getElementById("sidebarName").textContent = name;
    document.getElementById("sidebarAvatar").textContent = initial;
    document.getElementById("headerAvatar").textContent = initial;

    document.getElementById("settingsName").textContent = name;
    document.getElementById("settingsEmail").textContent =
      user.email || "Email unavailable";

    document.getElementById("settingsAvatar").textContent = initial;

    if (user.picture) {
      const picture = escapeHTML(user.picture);

      document.getElementById("sidebarAvatar").innerHTML =
        `<img src="${picture}" alt="Profile picture">`;

      document.getElementById("headerAvatar").innerHTML =
        `<img src="${picture}" alt="Profile picture">`;

      document.getElementById("settingsAvatar").innerHTML =
        `<img src="${picture}" alt="Profile picture">`;
    }

    const hour = new Date().getHours();
    let greeting = "Good morning";

    if (hour >= 12 && hour < 17) {
      greeting = "Good afternoon";
    } else if (hour >= 17) {
      greeting = "Good evening";
    }

    document.getElementById("welcomeMessage").textContent =
      `${greeting}, ${firstName}! 👋`;

    await loadEmailSettings();
  } catch (error) {
    console.error("Error loading user:", error);
  }
}

// Load email notification settings
async function loadEmailSettings() {
  const toggle = document.getElementById("emailReminderToggle");
  const status = document.getElementById("emailReminderStatus");

  if (!toggle || !status) return;

  try {
    const response = await fetch("/api/settings/notifications");

    if (!response.ok) {
      throw new Error("Could not load notification settings.");
    }

    const result = await response.json();

    toggle.checked = Boolean(result.email_reminders);
    toggle.disabled = false;

    updateEmailReminderStatus(toggle.checked);
  } catch (error) {
    console.error("Error loading email settings:", error);

    toggle.disabled = true;
    status.textContent = "Unable to load notification settings.";
  }
}

// Update notification status text
function updateEmailReminderStatus(enabled) {
  const status = document.getElementById("emailReminderStatus");

  if (!status) return;

  if (enabled) {
    status.textContent = "Email reminders are currently enabled.";
    status.style.color = "#16a34a";
  } else {
    status.textContent = "Email reminders are currently disabled.";
    status.style.color = "#dc2626";
  }
}

// Save email notification preference
async function updateEmailSettings(enabled) {
  const toggle = document.getElementById("emailReminderToggle");
  const status = document.getElementById("emailReminderStatus");

  if (!toggle || !status) return;

  toggle.disabled = true;
  status.textContent = "Saving your preference...";

  try {
    const response = await fetch("/api/settings/notifications", {
      method: "PUT",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        email_reminders: enabled,
      }),
    });

    const result = await response.json();

    if (!response.ok) {
      throw new Error(result.error || "Could not save your preference.");
    }

    toggle.checked = Boolean(result.email_reminders);

    updateEmailReminderStatus(toggle.checked);
  } catch (error) {
    console.error("Error updating email settings:", error);

    alert(error.message || "Something went wrong.");

    await loadEmailSettings();
  } finally {
    toggle.disabled = false;
  }
}

// Set up email notification switch
function setupEmailNotifications() {
  const toggle = document.getElementById("emailReminderToggle");

  if (!toggle) return;

  toggle.addEventListener("change", () => {
    updateEmailSettings(toggle.checked);
  });
}

// Display today's date
function displayTodayDate() {
  const today = new Date();

  document.getElementById("todayDate").textContent = today
    .toLocaleDateString("en-US", {
      weekday: "long",
      year: "numeric",
      month: "long",
      day: "numeric",
    })
    .toUpperCase();
}

// Update statistics
function updateStatistics() {
  const total = allTasks.length;

  const completed = allTasks.filter(
    (task) => Number(task.completed) === 1,
  ).length;

  const pending = total - completed;

  const progress = total === 0 ? 0 : Math.round((completed / total) * 100);

  document.getElementById("totalTasks").textContent = total;
  document.getElementById("completedTasks").textContent = completed;
  document.getElementById("pendingTasks").textContent = pending;
  document.getElementById("taskProgress").textContent = `${progress}%`;
}

// Format task date
function formatTaskDate(date) {
  if (!date) return "No date set";

  const taskDate = new Date(`${date}T00:00:00`);

  if (Number.isNaN(taskDate.getTime())) return date;

  return taskDate.toLocaleDateString("en-US", {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

// Format task time
function formatTaskTime(time) {
  if (!time) return "";

  const [hours, minutes] = time.split(":");
  const date = new Date();

  date.setHours(Number(hours), Number(minutes));

  return date.toLocaleTimeString("en-US", {
    hour: "numeric",
    minute: "2-digit",
  });
}

// Open add or edit task modal
function openTaskModal(task = null) {
  const isEditing = task !== null;

  document.querySelector(".task-modal")?.remove();

  const modal = document.createElement("div");
  modal.className = "task-modal";

  const categoryOptions = categories
    .map(
      (category) => `
    <option value="${category}"
      ${task && task.category === category ? "selected" : ""}>
      ${category}
    </option>
  `,
    )
    .join("");

  modal.innerHTML = `
    <div class="task-modal-content">

      <div class="modal-header">
        <h2>${isEditing ? "Edit Task" : "Add New Task"}</h2>
        <button type="button" class="close-modal">&times;</button>
      </div>

      <form id="taskForm">

        <label for="taskTitle">Task Title</label>

        <input
          type="text"
          id="taskTitle"
          placeholder="Enter task title"
          value="${escapeHTML(task?.title || "")}"
          required
        />

        <label for="taskCategory">Category</label>

        <select id="taskCategory" required>
          ${categoryOptions}
        </select>

        <label for="taskDate">Due Date</label>

        <input
          type="date"
          id="taskDate"
          value="${escapeHTML(task?.due_date || "")}"
        />

        <label for="taskTime">Due Time</label>

        <input
          type="time"
          id="taskTime"
          value="${escapeHTML(task?.due_time || "")}"
        />

        <button type="submit" class="add-button">
          ${isEditing ? "Update Task" : "Save Task"}
        </button>

      </form>
    </div>
  `;

  document.body.appendChild(modal);

  document.getElementById("taskTitle").focus();

  modal.querySelector(".close-modal").addEventListener("click", () => {
    modal.remove();
  });

  modal.addEventListener("click", (event) => {
    if (event.target === modal) {
      modal.remove();
    }
  });

  document.getElementById("taskForm").addEventListener("submit", (event) => {
    event.preventDefault();

    if (isEditing) {
      updateTask(task.id);
    } else {
      saveNewTask();
    }
  });
}

// Save a new task
async function saveNewTask() {
  const title = document.getElementById("taskTitle").value.trim();
  const category = document.getElementById("taskCategory").value;
  const due_date = document.getElementById("taskDate").value;
  const due_time = document.getElementById("taskTime").value;

  if (!title) {
    alert("Please enter a task title.");
    return;
  }

  try {
    const response = await fetch("/api/tasks", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        title,
        category,
        due_date,
        due_time,
      }),
    });

    const result = await response.json();

    if (!response.ok) {
      alert(result.error || "Could not save task.");
      return;
    }

    document.querySelector(".task-modal")?.remove();

    await loadTasks();
  } catch (error) {
    console.error("Error saving task:", error);
    alert("Something went wrong while saving your task.");
  }
}

// Update an existing task
async function updateTask(taskId) {
  const title = document.getElementById("taskTitle").value.trim();
  const category = document.getElementById("taskCategory").value;
  const due_date = document.getElementById("taskDate").value;
  const due_time = document.getElementById("taskTime").value;

  if (!title) {
    alert("Please enter a task title.");
    return;
  }

  try {
    const response = await fetch(`/api/tasks/${taskId}`, {
      method: "PUT",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        title,
        category,
        due_date,
        due_time,
      }),
    });

    const result = await response.json();

    if (!response.ok) {
      alert(result.error || "Could not update task.");
      return;
    }

    document.querySelector(".task-modal")?.remove();

    await loadTasks();
  } catch (error) {
    console.error("Error updating task:", error);
    alert("Something went wrong while updating your task.");
  }
}

// Load tasks from the database
async function loadTasks() {
  try {
    const response = await fetch("/api/tasks");

    if (!response.ok) {
      if (response.status === 401) {
        window.location.href = "/login";
      }

      return;
    }

    const result = await response.json();

    allTasks = Array.isArray(result) ? result : result.tasks || [];

    updateStatistics();
    displayTasks();
  } catch (error) {
    console.error("Error loading tasks:", error);
  }
}

// Display tasks based on selected navigation
function displayTasks() {
  const taskList = document.getElementById("taskList");
  const searchInput = document.getElementById("searchTasks");

  let filteredTasks = [...allTasks];

  if (currentView === "tasks") {
    filteredTasks = filteredTasks.filter(
      (task) => Number(task.completed) === 0,
    );
  }

  if (currentView === "completed") {
    filteredTasks = filteredTasks.filter(
      (task) => Number(task.completed) === 1,
    );
  }

  const searchTerm = searchInput.value.toLowerCase().trim();

  if (searchTerm) {
    filteredTasks = filteredTasks.filter(
      (task) =>
        String(task.title || "")
          .toLowerCase()
          .includes(searchTerm) ||
        String(task.category || "")
          .toLowerCase()
          .includes(searchTerm),
    );
  }

  if (filteredTasks.length === 0) {
    let message = "You haven't added any tasks. Start planning your day!";

    if (currentView === "tasks") {
      message = "You have no pending tasks. Great work!";
    }

    if (currentView === "completed") {
      message = "You haven't completed any tasks yet.";
    }

    taskList.innerHTML = `
      <div class="empty-state">
        <div class="empty-icon">✓</div>
        <h3>No tasks found</h3>
        <p>${message}</p>
      </div>
    `;

    return;
  }

  taskList.innerHTML = filteredTasks
    .map((task) => {
      const completed = Number(task.completed) === 1;

      return `
      <div class="task-item ${completed ? "completed" : ""}">

        <input
          type="checkbox"
          class="task-check"
          ${completed ? "checked" : ""}
          onchange="toggleTask(${task.id})"
          aria-label="Mark task as ${completed ? "pending" : "completed"}"
        />

        <div class="task-details">
          <h3>${escapeHTML(task.title)}</h3>

          <p>
            ${escapeHTML(task.category || "Personal")}
            · ${escapeHTML(formatTaskDate(task.due_date))}
            ${
              task.due_time
                ? " · " + escapeHTML(formatTaskTime(task.due_time))
                : ""
            }
          </p>
        </div>

        <span class="task-status ${completed ? "done" : "pending"}">
          ${completed ? "Completed" : "Pending"}
        </span>

        <div class="task-actions">

          <button
            class="edit-task"
            onclick="editTask(${task.id})"
            type="button"
          >
            Edit
          </button>

          <button
            class="delete-task"
            onclick="deleteTask(${task.id})"
            type="button"
            aria-label="Delete task"
          >
            &times;
          </button>

        </div>

      </div>
    `;
    })
    .join("");
}

// Open edit modal
function editTask(taskId) {
  const task = allTasks.find((item) => Number(item.id) === Number(taskId));

  if (task) {
    openTaskModal(task);
  }
}

// Mark task as completed or pending
async function toggleTask(taskId) {
  const task = allTasks.find((item) => Number(item.id) === Number(taskId));

  if (!task) {
    alert("Task not found.");
    await loadTasks();
    return;
  }

  const newStatus = Number(task.completed) === 1 ? 0 : 1;

  try {
    const response = await fetch(`/api/tasks/${taskId}`, {
      method: "PATCH",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        completed: newStatus,
      }),
    });

    const result = await response.json();

    if (!response.ok) {
      alert(result.error || "Could not update task status.");
      await loadTasks();
      return;
    }

    await loadTasks();
  } catch (error) {
    console.error("Error updating task status:", error);
    alert("Something went wrong while updating the task.");
    await loadTasks();
  }
}

// Delete task
async function deleteTask(taskId) {
  const confirmed = confirm("Are you sure you want to delete this task?");

  if (!confirmed) return;

  try {
    const response = await fetch(`/api/tasks/${taskId}`, {
      method: "DELETE",
    });

    const result = await response.json();

    if (!response.ok) {
      alert(result.error || "Could not delete task.");
      return;
    }

    await loadTasks();
  } catch (error) {
    console.error("Error deleting task:", error);
    alert("Something went wrong while deleting the task.");
  }
}

// Switch between dashboard sections
function showView(view) {
  currentView = view;

  const taskSection = document.getElementById("taskSection");
  const settingsPage = document.getElementById("settingsPage");
  const stats = document.querySelector(".stats");
  const searchInput = document.getElementById("searchTasks");
  const addButton = document.getElementById("addTaskButton");

  const navigationLinks = document.querySelectorAll(".nav-link[data-view]");

  navigationLinks.forEach((link) => {
    link.classList.toggle("active", link.dataset.view === view);
  });

  if (view === "settings") {
    taskSection.hidden = true;
    settingsPage.hidden = false;
    stats.hidden = true;
    searchInput.hidden = true;
    addButton.hidden = true;
    return;
  }

  taskSection.hidden = false;
  settingsPage.hidden = true;
  stats.hidden = false;
  searchInput.hidden = false;
  addButton.hidden = false;

  const heading = document.querySelector(".section-header h2");
  const description = document.querySelector(".section-header p");

  if (view === "overview") {
    heading.textContent = "Today's Tasks";
    description.textContent = "Manage all your activities.";
  } else if (view === "tasks") {
    heading.textContent = "My Tasks";
    description.textContent = "Manage your pending activities.";
  } else if (view === "completed") {
    heading.textContent = "Completed Tasks";
    description.textContent = "Review your finished activities.";
  }

  displayTasks();
}

// Handle sidebar navigation
function setupNavigation() {
  const navigationLinks = document.querySelectorAll(".nav-link[data-view]");

  navigationLinks.forEach((link) => {
    link.addEventListener("click", (event) => {
      event.preventDefault();
      showView(link.dataset.view);
    });
  });
}

// Set up dark mode
function setupDarkMode() {
  const darkModeToggle = document.getElementById("darkModeToggle");

  if (!darkModeToggle) return;

  const savedTheme = localStorage.getItem("taskflow-theme");

  if (savedTheme === "dark") {
    document.body.classList.add("dark-mode");
    darkModeToggle.checked = true;
  }

  darkModeToggle.addEventListener("change", () => {
    const isDark = darkModeToggle.checked;

    document.body.classList.toggle("dark-mode", isDark);

    localStorage.setItem("taskflow-theme", isDark ? "dark" : "light");
  });
}

// Search tasks
document.getElementById("searchTasks").addEventListener("input", () => {
  displayTasks();
});

// Add task button
document.getElementById("addTaskButton").addEventListener("click", () => {
  openTaskModal();
});

// Close modal with Escape key
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") {
    document.querySelector(".task-modal")?.remove();
  }
});

// Start application
displayTodayDate();
setupNavigation();
setupDarkMode();
setupEmailNotifications();
loadUser();
loadTasks();

// Register TaskFlow service worker
if ("serviceWorker" in navigator) {
  window.addEventListener("load", async () => {
    try {
      await navigator.serviceWorker.register("/sw.js");
      console.log("TaskFlow service worker registered successfully.");
    } catch (error) {
      console.error("TaskFlow service worker registration failed:", error);
    }
  });
}
