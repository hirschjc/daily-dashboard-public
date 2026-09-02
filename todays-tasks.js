/**
 * Today's Tasks Tab - Priority Queue System
 * Loads from Today's Priorities.md and uses task_prioritizer.py scoring logic
 */

let todaysTasks = [];
let todaysTasksContent = '';
let todaysTasksPath = "Today's Priorities.md";
let visibleTaskCount = 40;
let currentTaskOffset = 0;

/**
 * Load and render Today's Tasks
 */
async function loadTodaysTasks() {
    console.log('Loading Today\'s Tasks...');
    
    const result = await ipcRenderer.invoke('load-todays-priorities', { limit: visibleTaskCount });
    
    if (!result.success) {
        document.getElementById('content').innerHTML = `
            <div class="loading">
                <p>Error loading tasks: ${result.error}</p>
            </div>
        `;
        return;
    }
    
    todaysTasks = result.tasks;
    console.log(`Loaded ${todaysTasks.length} tasks from Today's Priorities`);
    
    renderTodaysTasks();
}

/**
 * Calculate time estimate for a task
 */
function estimateTaskTime(taskText, assignees) {
    if (taskText.length < 40 && assignees.length === 0) {
        return 5;
    }
    if (taskText.length < 100 && assignees.length <= 1) {
        return 15;
    }
    if (taskText.length > 100 || assignees.length > 1 || 
        taskText.toLowerCase().includes('review') || 
        taskText.toLowerCase().includes('plan')) {
        return 45;
    }
    return 20;
}

/**
 * Get task type indicator
 */
function getTaskTypeIndicator(timeEstimate, isUrgent) {
    if (isUrgent) return { emoji: '🔥', label: 'urgent', color: '#fc8181' };
    if (timeEstimate <= 10) return { emoji: '⚡', label: 'quick', color: '#48bb78' };
    return { emoji: '📋', label: 'focus', color: '#667eea' };
}

/**
 * Render Today's Tasks
 */
function renderTodaysTasks() {
    // Separate actionable vs waiting tasks
    const actionableTasks = todaysTasks.filter(t => !t.isWaiting && !t.isTicked);
    const waitingTasks = todaysTasks.filter(t => t.isWaiting || t.isTicked);
    
    // Calculate momentum
    const totalTasks = actionableTasks.length;
    const completedCount = 0; // We'll track this separately
    
    let html = `
        <div style="padding: 20px;">
            <!-- Header with task count -->
            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px;">
                <h2 style="font-size: 20px; color: #667eea; margin: 0;">📋 Today's Priority Queue</h2>
                <div style="font-size: 14px; color: #718096;">
                    <strong>${actionableTasks.length}</strong> tasks ready
                </div>
            </div>
            
            <!-- Time Filter Buttons -->
            <div style="display: flex; gap: 10px; margin-bottom: 20px;">
                <button class="time-filter-btn active" onclick="filterTasksByTime('all')">Show All</button>
                <button class="time-filter-btn" onclick="filterTasksByTime('15')">I have 15 min</button>
                <button class="time-filter-btn" onclick="filterTasksByTime('60')">I have 1 hour</button>
            </div>
            
            <!-- Task List -->
            <ul class="task-list" style="list-style: none;">
    `;
    
    // Group tasks by score tier
    const urgentOverdue = actionableTasks.filter(t => t.score >= 60);
    const dueSoon = actionableTasks.filter(t => t.score >= 40 && t.score < 60);
    const highPriority = actionableTasks.filter(t => t.score >= 20 && t.score < 40);
    const otherTasks = actionableTasks.filter(t => t.score < 20);
    
    // Render sections
    if (urgentOverdue.length > 0) {
        html += '<li style="font-weight: 700; color: #c53030; font-size: 13px; margin: 15px 0 10px 0; text-transform: uppercase; letter-spacing: 0.5px;">🔥 Urgent & Overdue</li>';
        urgentOverdue.forEach(task => {
            html += renderTaskItem(task);
        });
    }
    
    if (dueSoon.length > 0) {
        html += '<li style="font-weight: 700; color: #d69e2e; font-size: 13px; margin: 15px 0 10px 0; text-transform: uppercase; letter-spacing: 0.5px;">📅 Due Soon</li>';
        dueSoon.forEach(task => {
            html += renderTaskItem(task);
        });
    }
    
    if (highPriority.length > 0) {
        html += '<li style="font-weight: 700; color: #667eea; font-size: 13px; margin: 15px 0 10px 0; text-transform: uppercase; letter-spacing: 0.5px;">🎯 High Priority</li>';
        highPriority.forEach(task => {
            html += renderTaskItem(task);
        });
    }
    
    if (otherTasks.length > 0) {
        html += '<li style="font-weight: 700; color: #718096; font-size: 13px; margin: 15px 0 10px 0; text-transform: uppercase; letter-spacing: 0.5px;">📋 Other Tasks</li>';
        otherTasks.forEach(task => {
            html += renderTaskItem(task);
        });
    }
    
    html += '</ul>';
    
    // Waiting section (collapsed)
    if (waitingTasks.length > 0) {
        html += `
            <details style="margin-top: 30px; background: #f7fafc; padding: 15px; border-radius: 8px; border-left: 4px solid #ed8936;">
                <summary style="cursor: pointer; font-weight: 600; font-size: 15px; color: #2d3748; user-select: none;">
                    ⏸️ Waiting on Others (${waitingTasks.length})
                </summary>
                <ul class="task-list" style="list-style: none; margin-top: 15px; padding-left: 0;">
        `;
        
        waitingTasks.forEach(task => {
            html += renderTaskItem(task, true);
        });
        
        html += '</ul></details>';
    }
    
    html += '</div>';
    
    document.getElementById('content').innerHTML = html;
}

/**
 * Render a single task item
 */
function renderTaskItem(task, isWaiting = false) {
    const timeEstimate = estimateTaskTime(task.cleanText, task.assignees);
    const typeIndicator = getTaskTypeIndicator(timeEstimate, task.isUrgent);
    const timeLabel = timeEstimate < 60 ? `${timeEstimate} min` : `${Math.round(timeEstimate / 60)} hr`;
    
    // Build assignee display
    let assigneeHtml = '';
    if (task.assignees.length > 0) {
        assigneeHtml = '<div style="display: flex; gap: 4px; flex-wrap: wrap; margin-top: 4px;">';
        task.assignees.forEach(a => {
            assigneeHtml += `<span class="assignee-tag">${a.name}</span>`;
        });
        assigneeHtml += '</div>';
    }
    
    // Build due date display
    let dueDateHtml = '';
    if (task.dueDate) {
        const dateObj = new Date(task.dueDate + 'T00:00:00');
        const dateStr = dateObj.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
        let dateColor = '#718096';
        if (task.daysUntilDue < 0) {
            dateColor = '#c53030';
            dueDateHtml = `<span style="font-size: 11px; color: ${dateColor}; font-weight: 600;">📅 OVERDUE (${dateStr})</span>`;
        } else if (task.daysUntilDue === 0) {
            dateColor = '#d69e2e';
            dueDateHtml = `<span style="font-size: 11px; color: ${dateColor}; font-weight: 600;">📅 DUE TODAY</span>`;
        } else if (task.daysUntilDue <= 3) {
            dateColor = '#d69e2e';
            dueDateHtml = `<span style="font-size: 11px; color: ${dateColor}; font-weight: 600;">📅 ${dateStr}</span>`;
        } else {
            dueDateHtml = `<span style="font-size: 11px; color: ${dateColor};">📅 ${dateStr}</span>`;
        }
    }
    
    const bgColor = isWaiting ? '#f7fafc' : '#fff';
    const textColor = isWaiting ? '#718096' : '#2d3748';
    const borderColor = isWaiting ? '#ed8936' : typeIndicator.color;
    
    return `
        <li class="task-item ${isWaiting ? 'ticked' : ''}" 
            data-line="${task.lineNumber}"
            data-time-estimate="${timeEstimate}"
            style="margin-bottom: 8px; padding: 12px; background: ${bgColor}; border-radius: 6px; border-left: 4px solid ${borderColor}; display: flex; align-items: flex-start; gap: 10px; transition: all 0.3s;">
            <div style="font-size: 20px; flex-shrink: 0;">${isWaiting ? '⏸️' : typeIndicator.emoji}</div>
            <div class="task-content" style="flex: 1;">
                <div style="display: flex; align-items: center; gap: 8px; margin-bottom: 4px;">
                    <div class="task-text" style="flex: 1; font-size: 14px; line-height: 1.4; color: ${textColor};">${task.cleanText}</div>
                    <span style="font-size: 11px; color: #a0aec0; font-weight: 600; white-space: nowrap;">${timeLabel}</span>
                </div>
                ${assigneeHtml}
                ${dueDateHtml ? `<div style="margin-top: 4px;">${dueDateHtml}</div>` : ''}
            </div>
            <div class="task-actions" style="display: flex; gap: 4px;">
                ${isWaiting ? 
                    `<button class="task-action-btn complete" onclick="completePriorityTask(${task.lineNumber})">Done</button>
                     <button class="task-action-btn" onclick="untickPriorityTask(${task.lineNumber})">Untick</button>` :
                    `<button class="task-action-btn tick" onclick="tickPriorityTask(${task.lineNumber})">Tick</button>
                     <button class="task-action-btn complete" onclick="completePriorityTask(${task.lineNumber})">Done</button>`
                }
            </div>
        </li>
    `;
}

/**
 * Tick a task in Today's Priorities (mark as waiting)
 */
async function tickPriorityTask(lineNumber) {
    const task = todaysTasks.find(t => t.lineNumber === lineNumber);
    if (!task) {
        console.error('Task not found for line:', lineNumber);
        return;
    }
    
    // Toggle checkbox
    let newLine = task.originalLine;
    if (newLine.includes('- [ ]')) {
        newLine = newLine.replace('- [ ]', '- [x]');
    } else if (newLine.includes('- [x]')) {
        newLine = newLine.replace('- [x]', '- [ ]');
    }
    
    const result = await ipcRenderer.invoke('update-task-in-priorities', {
        lineNumber: lineNumber,
        newLine: newLine
    });
    
    if (result.success) {
        // Clear cache and reload tasks with fresh line numbers
        todaysTasks = [];
        await loadTodaysTasks();
        checkAndReplenish();
    } else {
        console.error('Failed to update task:', result.error);
    }
}

/**
 * Untick a task (remove waiting status)
 */
async function untickPriorityTask(lineNumber) {
    await tickPriorityTask(lineNumber); // Same logic, just toggles
}

/**
 * Complete a task from Today's Priorities
 */
async function completePriorityTask(lineNumber) {
    const task = todaysTasks.find(t => t.lineNumber === lineNumber);
    if (!task) {
        console.error('Task not found for line:', lineNumber);
        return;
    }
    
    const result = await ipcRenderer.invoke('complete-task-from-priorities', {
        lineNumber: lineNumber,
        sourceFile: task.sourceFile
    });
    
    if (result.success) {
        // Show success toast
        showCompletionToast(result.taskText);
        
        // Clear cache and reload tasks with fresh line numbers
        todaysTasks = [];
        await loadTodaysTasks();
        checkAndReplenish();
    } else {
        console.error('Failed to complete task:', result.error);
        alert(`Error completing task: ${result.error}`);
    }
}

/**
 * Check if we need to load more tasks (auto-replenishment)
 */
function checkAndReplenish() {
    const actionableTasks = todaysTasks.filter(t => !t.isWaiting && !t.isTicked);
    
    console.log(`Actionable tasks: ${actionableTasks.length}`);
    
    // If we drop below 25 visible tasks, load more
    if (actionableTasks.length < 25 && actionableTasks.length < visibleTaskCount) {
        console.log('Replenishing task queue...');
        visibleTaskCount += 15;
        loadTodaysTasks();
    }
}

/**
 * Filter tasks by time estimate
 */
function filterTasksByTime(filter) {
    // Update button states
    document.querySelectorAll('.time-filter-btn').forEach(btn => {
        btn.classList.remove('active');
    });
    event.target.classList.add('active');
    
    // Show/hide tasks based on filter
    const tasks = document.querySelectorAll('.task-item:not(.ticked)');
    tasks.forEach(task => {
        const timeEstimate = parseInt(task.dataset.timeEstimate);
        let show = false;
        
        if (filter === 'all') {
            show = true;
        } else if (filter === '15') {
            show = timeEstimate <= 15;
        } else if (filter === '60') {
            show = timeEstimate <= 60;
        }
        
        task.style.display = show ? 'flex' : 'none';
    });
}

// Initialize when tab is switched
function initTodaysTasks() {
    if (todaysTasks.length === 0) {
        loadTodaysTasks();
    }
}
