(function () {
  "use strict";

  var boardEl = document.getElementById("board");
  if (!boardEl) {
    return;
  }

  var boardId = Number(boardEl.dataset.boardId);
  var currentUser = boardEl.dataset.username || "";
  var presenceEl = document.getElementById("presence");
  var connectionEl = document.getElementById("connection");
  var connectionTextEl = document.getElementById("connection-text");
  var columnForm = document.getElementById("column-form");
  var columnInput = document.getElementById("column-title");
  var toastStack = document.getElementById("toast-stack");
  var renameDialog = document.getElementById("rename-dialog");
  var deleteDialog = document.getElementById("delete-dialog");

  var boardState = null;
  var pendingState = null;
  var draggedTask = null;
  var eventSource = null;

  function esc(value) {
    return String(value == null ? "" : value).replace(/[&<>"']/g, function (ch) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch];
    });
  }

  function authorClass(name) {
    var text = String(name || "?");
    var hash = 0;
    for (var i = 0; i < text.length; i++) {
      hash = (hash + text.charCodeAt(i) * (i + 3)) % 997;
    }
    return "av-" + (hash % 5);
  }

  function formatShortDate(value) {
    var match = /^(\d{4})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2})/.exec(String(value || ""));
    return match ? match[3] + "." + match[2] + ", " + match[4] + ":" + match[5] : "";
  }

  function setConnection(status, label) {
    if (!connectionEl) {
      return;
    }
    connectionEl.classList.remove("online", "offline", "connecting");
    connectionEl.classList.add(status);
    if (connectionTextEl) {
      connectionTextEl.textContent = label;
    }
  }

  function renderPresence(users) {
    if (!presenceEl) {
      return;
    }
    presenceEl.innerHTML = "";
    var list = Array.isArray(users) ? users : [];
    var label = document.createElement("span");
    label.className = "presence-label";
    label.textContent = "Онлайн: " + list.length;
    presenceEl.appendChild(label);
    list.forEach(function (name) {
      var chip = document.createElement("span");
      chip.className = "presence-chip" + (name === currentUser ? " me" : "");
      var dot = document.createElement("span");
      dot.className = "dot";
      chip.appendChild(dot);
      chip.appendChild(document.createTextNode(String(name)));
      presenceEl.appendChild(chip);
    });
  }

  function taskHtml(task) {
    var author = task.created_by || "?";
    var initial = String(author).charAt(0).toUpperCase() || "?";
    var date = formatShortDate(task.updated_at);
    return (
      '<article class="task" draggable="true" tabindex="0" data-task-id="' + esc(task.id) + '" aria-label="Задача: ' + esc(task.title) + '">' +
        '<button type="button" class="task-delete" title="Удалить задачу" aria-label="Удалить задачу">×</button>' +
        '<div class="task-title" title="Дважды щёлкните, чтобы переименовать">' + esc(task.title) + "</div>" +
        '<div class="task-meta">' +
          '<span class="task-avatar ' + authorClass(author) + '" aria-hidden="true">' + esc(initial) + "</span>" +
          '<span class="task-author">' + esc(author) + "</span>" +
          (date ? '<span class="task-date">' + esc(date) + "</span>" : "") +
        "</div>" +
      "</article>"
    );
  }

  function columnHtml(column, index) {
    var tasks = Array.isArray(column.tasks) ? column.tasks : [];
    var body = tasks.length
      ? tasks.map(taskHtml).join("")
      : '<div class="column-empty">Перетащите задачу сюда или добавьте новую</div>';
    return (
      '<section class="column tone-' + (index % 5) + '" data-column-id="' + esc(column.id) + '">' +
        '<header class="column-head">' +
          '<div class="column-title-wrap">' +
            '<span class="column-bullet" aria-hidden="true"></span>' +
            '<h2 class="column-title" title="' + esc(column.title) + '">' + esc(column.title) + "</h2>" +
          "</div>" +
          '<span class="column-count" title="Задач в колонке">' + tasks.length + "</span>" +
        "</header>" +
        '<div class="tasks" data-column-id="' + esc(column.id) + '">' + body + "</div>" +
        '<div class="column-foot">' +
          '<form class="add-task" data-column-id="' + esc(column.id) + '">' +
            '<input type="text" placeholder="Новая задача…" maxlength="120" autocomplete="off" aria-label="Новая задача в колонке ' + esc(column.title) + '">' +
            '<button type="submit" class="add-submit" title="Добавить задачу" aria-label="Добавить задачу">+</button>' +
          "</form>" +
        "</div>" +
      "</section>"
    );
  }

  function renderBoard(nextState) {
    if (!nextState || !Array.isArray(nextState.columns)) {
      return;
    }
    boardState = nextState;
    if (draggedTask) {
      pendingState = nextState;
      return;
    }
    if (!nextState.columns.length) {
      boardEl.innerHTML =
        '<div class="board-empty glass-panel">' +
          '<div class="empty-orb" aria-hidden="true">+</div>' +
          "<h2>На этой доске пока нет колонок</h2>" +
          "<p>Добавьте первую колонку в поле выше, например «Бэклог» или «В работе».</p>" +
        "</div>";
      return;
    }
    boardEl.innerHTML = nextState.columns.map(columnHtml).join("");
  }

  function showToast(message) {
    if (!toastStack) {
      return;
    }
    var toast = document.createElement("div");
    toast.className = "toast";
    toast.setAttribute("role", "alert");
    var icon = document.createElement("span");
    icon.className = "toast-icon";
    icon.setAttribute("aria-hidden", "true");
    icon.textContent = "!";
    var text = document.createElement("span");
    text.className = "toast-text";
    text.textContent = message;
    var close = document.createElement("button");
    close.type = "button";
    close.className = "toast-close";
    close.setAttribute("aria-label", "Закрыть уведомление");
    close.textContent = "×";
    var remove = function () {
      if (!toast.parentNode) {
        return;
      }
      toast.classList.add("leaving");
      window.setTimeout(function () {
        if (toast.parentNode) {
          toast.remove();
        }
      }, 210);
    };
    close.addEventListener("click", remove);
    toast.appendChild(icon);
    toast.appendChild(text);
    toast.appendChild(close);
    toastStack.appendChild(toast);
    while (toastStack.children.length > 3) {
      toastStack.removeChild(toastStack.firstElementChild);
    }
    window.setTimeout(remove, 5200);
  }

  async function api(method, path, data) {
    var options = { method: method, headers: { Accept: "application/json" }, credentials: "same-origin" };
    if (data !== undefined) {
      options.headers["Content-Type"] = "application/json";
      options.body = JSON.stringify(data);
    }
    var response;
    try {
      response = await fetch(path, options);
    } catch (err) {
      setConnection("offline", "Нет соединения");
      throw new Error("Нет соединения с сервером. Проверьте, что приложение запущено.");
    }
    var payload = {};
    try {
      payload = await response.json();
    } catch (err) {
      payload = {};
    }
    if (!response.ok) {
      if (response.status === 401) {
        window.location.href = "/login";
        throw new Error("Требуется войти заново.");
      }
      throw new Error(payload.error || "Ошибка запроса (" + response.status + ")");
    }
    return payload;
  }

  async function refreshBoard(silent) {
    try {
      var fresh = await api("GET", "/api/boards/" + boardId);
      renderBoard(fresh);
      return true;
    } catch (err) {
      if (!silent) {
        showToast(err.message);
      }
      return false;
    }
  }

  function openDialog(dialog, focusTarget) {
    return new Promise(function (resolve) {
      if (!dialog) {
        resolve(false);
        return;
      }
      if (dialog.open) {
        dialog.close("cancel");
      }
      dialog.returnValue = "";
      function onClose() {
        dialog.removeEventListener("close", onClose);
        resolve(dialog.returnValue === "ok");
      }
      dialog.addEventListener("close", onClose);
      dialog.showModal();
      if (focusTarget) {
        window.setTimeout(function () {
          if (!dialog.open) {
            return;
          }
          focusTarget.focus();
          if (typeof focusTarget.select === "function") {
            focusTarget.select();
          }
        }, 20);
      }
    });
  }

  async function renameTask(taskId, currentTitle) {
    var input = document.getElementById("rename-input");
    if (!renameDialog || !input) {
      return;
    }
    input.value = currentTitle;
    var ok = await openDialog(renameDialog, input);
    var title = input.value.trim();
    if (!ok || !title || title === currentTitle) {
      return;
    }
    try {
      await api("PATCH", "/api/tasks/" + taskId, { title: title });
      await refreshBoard(true);
    } catch (err) {
      showToast(err.message);
    }
  }

  async function deleteTask(taskId, title) {
    if (!deleteDialog) {
      return;
    }
    var titleEl = document.getElementById("delete-task-title");
    if (titleEl) {
      titleEl.textContent = title;
    }
    var cancelBtn = deleteDialog.querySelector('button[value="cancel"]');
    var ok = await openDialog(deleteDialog, cancelBtn);
    if (!ok) {
      return;
    }
    try {
      await api("DELETE", "/api/tasks/" + taskId);
      await refreshBoard(true);
    } catch (err) {
      showToast(err.message);
    }
  }

  function findTask(taskId) {
    if (!boardState || !Array.isArray(boardState.columns)) {
      return null;
    }
    for (var i = 0; i < boardState.columns.length; i++) {
      var tasks = boardState.columns[i].tasks || [];
      for (var j = 0; j < tasks.length; j++) {
        if (Number(tasks[j].id) === Number(taskId)) {
          return tasks[j];
        }
      }
    }
    return null;
  }

  function taskFromEvent(event) {
    var taskEl = event.target.closest(".task");
    if (!taskEl) {
      return null;
    }
    var taskId = Number(taskEl.dataset.taskId);
    var task = findTask(taskId);
    if (!task) {
      var titleNode = taskEl.querySelector(".task-title");
      task = { id: taskId, title: titleNode ? titleNode.textContent : "" };
    }
    return task;
  }

  function connectEvents() {
    if (eventSource) {
      eventSource.close();
    }
    setConnection("connecting", "Подключение…");
    eventSource = new EventSource("/events?board_id=" + encodeURIComponent(boardId));
    eventSource.addEventListener("state", function (event) {
      try {
        renderBoard(JSON.parse(event.data));
        setConnection("online", "На связи");
      } catch (err) {
        showToast("Не удалось разобрать обновление доски.");
      }
    });
    eventSource.addEventListener("presence", function (event) {
      try {
        var data = JSON.parse(event.data);
        renderPresence(data.users || []);
      } catch (err) {
        /* ignore malformed presence payloads */
      }
    });
    eventSource.addEventListener("ping", function () {
      setConnection("online", "На связи");
    });
    eventSource.onopen = function () {
      setConnection("online", "На связи");
    };
    eventSource.onerror = function () {
      setConnection("offline", "Переподключение…");
    };
  }

  function cleanupDragUi() {
    if (draggedTask) {
      draggedTask.classList.remove("dragging");
    }
    var highlighted = boardEl.querySelectorAll(".tasks.drag-over");
    for (var i = 0; i < highlighted.length; i++) {
      highlighted[i].classList.remove("drag-over");
    }
    draggedTask = null;
    pendingState = null;
  }

  boardEl.addEventListener("dragstart", function (event) {
    var taskEl = event.target.closest(".task");
    if (!taskEl) {
      return;
    }
    draggedTask = taskEl;
    pendingState = null;
    if (event.dataTransfer) {
      event.dataTransfer.effectAllowed = "move";
      event.dataTransfer.setData("text/plain", taskEl.dataset.taskId || "");
    }
    window.setTimeout(function () {
      if (draggedTask === taskEl) {
        taskEl.classList.add("dragging");
      }
    }, 0);
  });

  boardEl.addEventListener("dragover", function (event) {
    if (!draggedTask) {
      return;
    }
    var list = event.target.closest(".tasks");
    if (!list) {
      return;
    }
    event.preventDefault();
    if (event.dataTransfer) {
      event.dataTransfer.dropEffect = "move";
    }
    var highlighted = boardEl.querySelectorAll(".tasks.drag-over");
    for (var i = 0; i < highlighted.length; i++) {
      if (highlighted[i] !== list) {
        highlighted[i].classList.remove("drag-over");
      }
    }
    list.classList.add("drag-over");
    var placeholder = list.querySelector(".column-empty");
    if (placeholder) {
      placeholder.remove();
    }
    var siblings = Array.prototype.slice.call(list.querySelectorAll(".task:not(.dragging)"));
    var insertBefore = null;
    for (var j = 0; j < siblings.length; j++) {
      var rect = siblings[j].getBoundingClientRect();
      if (event.clientY < rect.top + rect.height / 2) {
        insertBefore = siblings[j];
        break;
      }
    }
    if (insertBefore) {
      if (draggedTask.nextElementSibling !== insertBefore) {
        list.insertBefore(draggedTask, insertBefore);
      }
    } else if (list.lastElementChild !== draggedTask) {
      list.appendChild(draggedTask);
    }
  });

  boardEl.addEventListener("drop", function (event) {
    if (!draggedTask) {
      return;
    }
    var list = event.target.closest(".tasks");
    if (!list) {
      return;
    }
    event.preventDefault();
    var taskEl = draggedTask;
    var taskId = Number(taskEl.dataset.taskId);
    var columnId = Number(list.dataset.columnId);
    var position = Array.prototype.indexOf.call(list.querySelectorAll(".task"), taskEl);
    cleanupDragUi();
    if (!taskId || !columnId || position < 0) {
      return;
    }
    api("POST", "/api/tasks/" + taskId + "/move", { column_id: columnId, position: position })
      .then(function () {
        return refreshBoard(true);
      })
      .catch(function (err) {
        showToast(err.message);
        refreshBoard(true);
      });
  });

  boardEl.addEventListener("dragend", function () {
    if (draggedTask) {
      cleanupDragUi();
      if (boardState) {
        renderBoard(boardState);
      }
    } else {
      var highlighted = boardEl.querySelectorAll(".tasks.drag-over");
      for (var i = 0; i < highlighted.length; i++) {
        highlighted[i].classList.remove("drag-over");
      }
    }
  });

  boardEl.addEventListener("click", function (event) {
    var button = event.target.closest(".task-delete");
    if (!button) {
      return;
    }
    var task = taskFromEvent(event);
    if (task) {
      deleteTask(task.id, task.title);
    }
  });

  boardEl.addEventListener("dblclick", function (event) {
    if (event.target.closest(".task-delete")) {
      return;
    }
    var task = taskFromEvent(event);
    if (task) {
      renameTask(task.id, task.title);
    }
  });

  boardEl.addEventListener("keydown", function (event) {
    if (event.target.closest(".task-delete")) {
      return;
    }
    var taskEl = event.target.closest(".task");
    if (!taskEl) {
      return;
    }
    if (event.key === "Enter") {
      event.preventDefault();
      var task = taskFromEvent(event);
      if (task) {
        renameTask(task.id, task.title);
      }
    } else if (event.key === "Delete") {
      event.preventDefault();
      var taskToDelete = taskFromEvent(event);
      if (taskToDelete) {
        deleteTask(taskToDelete.id, taskToDelete.title);
      }
    }
  });

  boardEl.addEventListener("submit", async function (event) {
    var form = event.target.closest(".add-task");
    if (!form) {
      return;
    }
    event.preventDefault();
    var input = form.querySelector("input");
    if (!input) {
      return;
    }
    var title = input.value.trim();
    if (!title) {
      input.focus();
      return;
    }
    var columnId = form.dataset.columnId;
    input.value = "";
    try {
      await api("POST", "/api/columns/" + columnId + "/tasks", { title: title });
      await refreshBoard(true);
    } catch (err) {
      input.value = title;
      showToast(err.message);
      input.focus();
    }
  });

  if (columnForm && columnInput) {
    columnForm.addEventListener("submit", async function (event) {
      event.preventDefault();
      var title = columnInput.value.trim();
      if (!title) {
        columnInput.focus();
        return;
      }
      columnInput.value = "";
      try {
        await api("POST", "/api/boards/" + boardId + "/columns", { title: title });
        await refreshBoard(true);
      } catch (err) {
        columnInput.value = title;
        showToast(err.message);
        columnInput.focus();
      }
    });
  }

  [renameDialog, deleteDialog].forEach(function (dialog) {
    if (!dialog) {
      return;
    }
    dialog.addEventListener("click", function (event) {
      if (event.target === dialog) {
        dialog.close("cancel");
      }
    });
  });

  window.addEventListener("beforeunload", function () {
    if (eventSource) {
      eventSource.close();
    }
  });

  async function init() {
    await refreshBoard(false);
    connectEvents();
  }

  init();
})();
