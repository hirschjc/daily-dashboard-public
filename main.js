const { app, BrowserWindow, ipcMain } = require('electron');
const fs = require('fs').promises;
const path = require('path');
const os = require('os');

// Ensure Homebrew binaries are available to child processes (Electron strips PATH)
process.env.PATH = `/opt/homebrew/bin:/usr/local/bin:${process.env.PATH}`;

let mainWindow;
// Point this at your own vault, e.g. via OBSIDIAN_PATH in the environment.
const OBSIDIAN_PATH = process.env.OBSIDIAN_PATH
  || path.join(require('os').homedir(), 'Obsidian');

// Who counts as leadership / manager / team, for task scoring.
// Copy obsidian-scripts/people.config.example.json to people.config.json.
const PEOPLE = (() => {
  const empty = { skip: [], manager: [], directs: [] };
  try {
    const cfgPath = process.env.PEOPLE_CONFIG
      || path.join(__dirname, 'obsidian-scripts', 'people.config.json');
    const fsSync = require('fs');
    if (!fsSync.existsSync(cfgPath)) return empty;
    const cfg = JSON.parse(fsSync.readFileSync(cfgPath, 'utf8'));
    const norm = (xs) => (xs || []).map((x) => String(x).toLowerCase());
    return { skip: norm(cfg.skip), manager: norm(cfg.manager), directs: norm(cfg.directs) };
  } catch (e) {
    return empty;
  }
})();

function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1200,
    height: 800,
    alwaysOnTop: true,
    webPreferences: {
      nodeIntegration: true,
      contextIsolation: false
    },
    titleBarStyle: 'hiddenInset',
    backgroundColor: '#667eea'
  });

  mainWindow.loadFile('dashboard.html');
  
  // Open DevTools automatically
  mainWindow.webContents.openDevTools();
}

app.whenReady().then(createWindow);

app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') {
    app.quit();
  }
});

app.on('activate', () => {
  if (BrowserWindow.getAllWindows().length === 0) {
    createWindow();
  }
});

// Handle file reading
ipcMain.handle('read-file', async (event, filePath) => {
  try {
    const fullPath = path.join(OBSIDIAN_PATH, filePath);
    const content = await fs.readFile(fullPath, 'utf-8');
    return { success: true, content };
  } catch (error) {
    return { success: false, error: error.message };
  }
});

// Find most recent daily note
ipcMain.handle('find-most-recent-daily-note', async () => {
  try {
    const dailyNotesDir = path.join(OBSIDIAN_PATH, 'Daily Notes');
    const files = await fs.readdir(dailyNotesDir);
    
    // Filter for YYYY-MM-DD.md files and sort descending
    const dailyNotes = files
      .filter(f => /^\d{4}-\d{2}-\d{2}\.md$/.test(f))
      .sort()
      .reverse();
    
    if (dailyNotes.length > 0) {
      return { success: true, path: `Daily Notes/${dailyNotes[0]}` };
    }
    
    return { success: false, error: 'No daily notes found' };
  } catch (error) {
    return { success: false, error: error.message };
  }
});

// Handle file writing
ipcMain.handle('write-file', async (event, filePath, content) => {
  try {
    const fullPath = path.join(OBSIDIAN_PATH, filePath);
    await fs.mkdir(path.dirname(fullPath), { recursive: true });
    await fs.writeFile(fullPath, content, 'utf-8');
    return { success: true };
  } catch (error) {
    return { success: false, error: error.message };
  }
});

// Get list of all people from People folder
ipcMain.handle('get-people-list', async () => {
  try {
    const peopleDir = path.join(OBSIDIAN_PATH, 'People');
    const people = [];
    
    async function scanDirectory(dir) {
      const entries = await fs.readdir(dir, { withFileTypes: true });
      
      for (const entry of entries) {
        const fullPath = path.join(dir, entry.name);
        
        if (entry.isDirectory()) {
          await scanDirectory(fullPath);
        } else if (entry.name.endsWith('.md')) {
          // Parse filename: "Name @alias.md"
          const match = entry.name.match(/^(.+?)\s+@(\w+)\.md$/);
          if (match) {
            people.push({
              name: match[1],
              alias: match[2],
              fullName: `${match[1]} @${match[2]}`,
              path: fullPath.replace(OBSIDIAN_PATH + '/', '')
            });
          }
        }
      }
    }
    
    await scanDirectory(peopleDir);
    people.sort((a, b) => a.name.localeCompare(b.name));
    
    return { success: true, people };
  } catch (error) {
    return { success: false, error: error.message, people: [] };
  }
});

// Get categories from Complete Task List
ipcMain.handle('get-categories', async () => {
  try {
    const taskListPath = path.join(OBSIDIAN_PATH, 'To-Dos/Complete Task List.md');
    const content = await fs.readFile(taskListPath, 'utf-8');
    const lines = content.split('\n');
    const categories = [];
    let currentH2 = null;
    
    for (const line of lines) {
      if (line.startsWith('## ')) {
        // H2 header - top level category
        const title = line.replace(/^## /, '').trim();
        currentH2 = {
          name: title,
          displayName: title,
          level: 2,
          children: []
        };
        categories.push(currentH2);
      } else if (line.startsWith('### ') && currentH2) {
        // H3 header - nested category
        const title = line.replace(/^### /, '').trim();
        currentH2.children.push({
          name: title,
          displayName: `${currentH2.name} > ${title}`,
          level: 3,
          parent: currentH2.name
        });
      }
    }
    
    // Flatten for dropdown: H2s first, then H3s
    const flatCategories = [];
    categories.forEach(h2 => {
      flatCategories.push(h2);
      h2.children.forEach(h3 => {
        flatCategories.push(h3);
      });
    });
    
    return { success: true, categories: flatCategories };
  } catch (error) {
    return { success: false, error: error.message, categories: [] };
  }
});

// Find task category in Complete Task List
ipcMain.handle('find-task-category', async (event, taskText) => {
  try {
    const taskListPath = path.join(OBSIDIAN_PATH, 'To-Dos/Complete Task List.md');
    const content = await fs.readFile(taskListPath, 'utf-8');
    const lines = content.split('\n');
    
    let currentH2 = null;
    let currentH3 = null;
    
    // Normalize task text for comparison - more aggressive
    const normalizeTask = (text) => {
      return text
        .replace(/^- \[[x ]\] /, '')
        .replace(/\*\*/g, '') // Remove bold
        .replace(/\[\[([^\]]+?)\]\]/g, '$1') // Keep wiki link text
        .replace(/👤\s*@\w+/g, '')
        .replace(/👤\s*\[\[[^\]]+?\]\]/g, '')
        .replace(/📅\s*\d{4}-\d{2}-\d{2}/g, '')
        .replace(/📅\s*Due:[^🔥⏸️👤📁#\n]*/g, '')
        .replace(/📅[^🔥⏸️👤📁#\n]*/g, '')
        .replace(/📁\s*[^🔥⏸️👤📅#\n]+/g, '')
        .replace(/#\d+(?:\s|$)/g, '')
        .replace(/[🔥⏸️🗑️📁🔢]/g, '')
        .replace(/https?:\/\/[^\s]+/g, '') // Remove URLs
        .replace(/\s+/g, ' ')
        .trim()
        .toLowerCase();
    };
    
    const searchText = normalizeTask(taskText);
    console.log('Searching for:', searchText);
    
    for (const line of lines) {
      if (line.startsWith('## ') && !line.includes('Complete Task List')) {
        currentH2 = line.replace(/^## /, '').trim();
        currentH3 = null;
      } else if (line.startsWith('### ')) {
        currentH3 = line.replace(/^### /, '').trim();
      } else if (line.trim().startsWith('- [')) {
        const lineText = normalizeTask(line);
        if (lineText.includes(searchText) || searchText.includes(lineText)) {
          const category = currentH3 ? `${currentH2} > ${currentH3}` : currentH2;
          
          // Extract rank if present
          const rankMatch = line.match(/#(\d+)(?:\s|$)/);
          const rank = rankMatch ? parseInt(rankMatch[1]) : null;
          
          console.log('Found match in category:', category, 'rank:', rank);
          return { success: true, category, rank };
        }
      }
    }
    
    console.log('No match found');
    return { success: true, category: null, rank: null };
  } catch (error) {
    console.error('Error finding task category:', error);
    return { success: false, error: error.message, category: null, rank: null };
  }
});

// Update people page with task reference
ipcMain.handle('update-people-page', async (event, personPath, taskText, dailyNotePath, action) => {
  try {
    const fullPath = path.join(OBSIDIAN_PATH, personPath);
    let content = await fs.readFile(fullPath, 'utf-8');
    
    const taskLink = `- [ ] ${taskText} ([[${dailyNotePath.replace('.md', '')}]])`;
    
    if (action === 'add') {
      // Add to Active Tasks section (or create it)
      if (content.includes('## Active Tasks')) {
        content = content.replace(
          /## Active Tasks\n/,
          `## Active Tasks\n${taskLink}\n`
        );
      } else {
        content += `\n\n## Active Tasks\n${taskLink}\n`;
      }
    } else if (action === 'remove') {
      // Remove the task line
      const lines = content.split('\n');
      const filtered = lines.filter(line => !line.includes(taskText));
      content = filtered.join('\n');
    }
    
    await fs.writeFile(fullPath, content, 'utf-8');
    return { success: true };
  } catch (error) {
    return { success: false, error: error.message };
  }
});

// Handle file watching
const chokidar = require('chokidar');
let watchers = new Map();

ipcMain.handle('watch-file', async (event, filePath) => {
  const fullPath = path.join(OBSIDIAN_PATH, filePath);
  
  // Close existing watcher for this file if it exists
  if (watchers.has(filePath)) {
    await watchers.get(filePath).close();
  }
  
  const watcher = chokidar.watch(fullPath, {
    persistent: true,
    ignoreInitial: true
  });
  
  watcher.on('change', () => {
    // Emit specific event based on file type
    if (filePath.includes('Running tasks to feed Kiro')) {
      mainWindow.webContents.send('running-tasks-changed');
    } else {
      mainWindow.webContents.send('file-changed');
    }
  });
  
  watchers.set(filePath, watcher);
  
  return { success: true };
});

// Toggle always on top
ipcMain.handle('set-always-on-top', async (event, alwaysOnTop) => {
  mainWindow.setAlwaysOnTop(alwaysOnTop);
  return { success: true };
});

// Process running tasks - calls the Python script
ipcMain.handle('process-running-tasks', async () => {
  const { spawn } = require('child_process');
  
  try {
    const scriptPath = path.join(__dirname, 'obsidian-scripts', 'process-running-tasks.py');
    
    return new Promise((resolve, reject) => {
      const python = spawn('python3', [scriptPath]);
      
      let stdout = '';
      let stderr = '';
      
      python.stdout.on('data', (data) => {
        stdout += data.toString();
      });
      
      python.stderr.on('data', (data) => {
        stderr += data.toString();
      });
      
      python.on('close', (code) => {
        if (code === 0) {
          resolve({ 
            success: true, 
            summary: stdout || 'Tasks processed successfully',
            output: stdout
          });
        } else {
          resolve({ 
            success: false, 
            error: stderr || `Script exited with code ${code}`,
            output: stdout
          });
        }
      });
      
      python.on('error', (error) => {
        reject({ 
          success: false, 
          error: error.message 
        });
      });
    });
  } catch (error) {
    return { 
      success: false, 
      error: error.message 
    };
  }
});


// ============================================================================
// Atomic Task Completion System
// ============================================================================

/**
 * Complete a task atomically - remove from source file and add to Done Today
 * This is a transaction that either fully succeeds or fully fails
 */
ipcMain.handle('complete-task-atomic', async (event, { lineNumber, originalLine, sourceFile: sourceFileName, dailyNotePath }) => {
  const backups = new Map();
  
  try {
    // Step 1: Read daily note
    const dailyNoteFullPath = path.join(OBSIDIAN_PATH, dailyNotePath);
    const dailyNoteContent = await fs.readFile(dailyNoteFullPath, 'utf-8');
    backups.set(dailyNoteFullPath, dailyNoteContent);
    
    // Determine the task text — prefer originalLine (exact text from source file)
    // so we don't accidentally match a wrong line in the daily note by line number.
    let taskText;
    if (originalLine) {
      taskText = originalLine
        .replace(/^- \[[x ]\] /, '')
        .replace(/🗑️/g, '')
        .trim();
    } else {
      // Fallback: try to find it in the daily note by line number (legacy path)
      const lines = dailyNoteContent.split('\n');
      const taskLine = lines[lineNumber];
      if (!taskLine) {
        return { success: false, error: 'Task line not found' };
      }
      taskText = taskLine
        .replace(/^- \[[x ]\] /, '')
        .replace(/🗑️/g, '')
        .trim();
    }
    
    // Step 2: Find and remove task from source To-Do file
    const todosDir = path.join(OBSIDIAN_PATH, 'To-Dos');
    const taskFiles = sourceFileName ? [sourceFileName] : [
      'Recruiting & Hiring.md',
      'Strategic Planning.md',
      'Tech & Product.md',
      'Operations & Partnerships.md',
      'Marketing & Communications.md',
      'International.md',
      'People & Talent.md',
      'Professional Growth.md',
      'Admin.md',
      'Personal.md',
      'Backlog.md'
    ];
    
    let sourceFile = null;
    let sourceContent = null;
    let taskLineInSource = null;
    
    for (const fileName of taskFiles) {
      const filePath = path.join(todosDir, fileName);
      try {
        const content = await fs.readFile(filePath, 'utf-8');
        const contentLines = content.split('\n');
        
        // If we have the exact originalLine, match it exactly first
        if (originalLine) {
          const exactMatch = contentLines.find(l => l === originalLine);
          if (exactMatch) {
            sourceFile = filePath;
            sourceContent = content;
            taskLineInSource = exactMatch;
            backups.set(sourceFile, sourceContent);
            break;
          }
        }
        
        // Fallback: fuzzy match on first 50 chars of task text
        const searchText = taskText.substring(0, 50).toLowerCase();
        for (const line of contentLines) {
          if (line.toLowerCase().includes(searchText)) {
            sourceFile = filePath;
            sourceContent = content;
            taskLineInSource = line;
            backups.set(sourceFile, sourceContent);
            break;
          }
        }
        
        if (sourceFile) break;
      } catch (err) {
        continue;
      }
    }
    
    // Step 3: Remove from source file (if found)
    if (sourceFile && sourceContent && taskLineInSource) {
      const updatedSource = sourceContent.replace(taskLineInSource + '\n', '');
      await fs.writeFile(sourceFile, updatedSource, 'utf-8');
    }
    
    // Step 4: Add to Done Today section in daily note
    let updatedDailyNote = dailyNoteContent;
    const completedTask = `- ✅ ${taskText}`;
    
    const doneSectionMatch = updatedDailyNote.match(/##\s*✅\s*Done Today/i);
    
    if (doneSectionMatch) {
      const insertPos = doneSectionMatch.index + doneSectionMatch[0].length;
      const nextNewline = updatedDailyNote.indexOf('\n', insertPos);
      if (nextNewline !== -1) {
        updatedDailyNote = 
          updatedDailyNote.substring(0, nextNewline + 1) +
          completedTask + '\n' +
          updatedDailyNote.substring(nextNewline + 1);
      }
    } else {
      if (!updatedDailyNote.endsWith('\n')) {
        updatedDailyNote += '\n';
      }
      updatedDailyNote += `\n## ✅ Done Today\n${completedTask}\n`;
    }
    
    // Step 5: Remove task from daily note using TEXT MATCH, not line number.
    // Line number from the source file is NOT the same as the line number in the daily note.
    const targetLine = originalLine || null;
    const searchText50 = taskText.substring(0, 50).toLowerCase();
    const dailyLines = updatedDailyNote.split('\n');
    const dailyTaskIdx = dailyLines.findIndex(l => {
      if (targetLine && l === targetLine) return true;
      return l.trim().startsWith('- [') && l.toLowerCase().includes(searchText50);
    });
    
    if (dailyTaskIdx !== -1) {
      dailyLines.splice(dailyTaskIdx, 1);
      updatedDailyNote = dailyLines.join('\n');
    }
    // If not found in daily note, that's fine — it may only live in the source file
    
    // Step 6: Write updated daily note
    await fs.writeFile(dailyNoteFullPath, updatedDailyNote, 'utf-8');
    
    // Success!
    return {
      success: true,
      taskText: taskText,
      removedFromSource: sourceFile ? path.basename(sourceFile) : null,
      addedToDoneToday: true
    };
    
  } catch (error) {
    // Rollback on error
    console.error('Task completion failed, rolling back:', error);
    
    for (const [filePath, content] of backups) {
      try {
        await fs.writeFile(filePath, content, 'utf-8');
      } catch (rollbackError) {
        console.error('Rollback failed for', filePath, rollbackError);
      }
    }
    
    return {
      success: false,
      error: error.message
    };
  }
});

/**
 * Add a new task to a category file
 */
ipcMain.handle('add-task-to-category', async (event, { taskLine, category }) => {
  try {
    // Map category to task file
    const categoryFileMap = {
      'Recruiting & Hiring': 'Recruiting & Hiring.md',
      'Strategic Planning': 'Strategic Planning.md',
      'Tech & Product': 'Tech & Product.md',
      'Operations & Partnerships': 'Operations & Partnerships.md',
      'Marketing & Communications': 'Marketing & Communications.md',
      'International': 'International.md',
      'People & Talent': 'People & Talent.md',
      'Professional Growth': 'Professional Growth.md',
      'Admin': 'Admin.md',
      'Personal': 'Personal.md',
      'Backlog': 'Backlog.md'
    };
    
    const fileName = categoryFileMap[category];
    if (!fileName) {
      return { success: false, error: 'Unknown category' };
    }
    
    const filePath = path.join(OBSIDIAN_PATH, 'To-Dos', fileName);
    
    // Read current content
    let content = await fs.readFile(filePath, 'utf-8');
    
    // Find the right place to insert (after header, before first task or at end)
    const lines = content.split('\n');
    let insertIndex = lines.length;
    
    // Look for first task line
    for (let i = 0; i < lines.length; i++) {
      if (lines[i].trim().startsWith('- [ ]') || lines[i].trim().startsWith('- [x]')) {
        insertIndex = i;
        break;
      }
    }
    
    // Insert task
    lines.splice(insertIndex, 0, taskLine);
    
    // Write back
    await fs.writeFile(filePath, lines.join('\n'), 'utf-8');
    
    return { success: true };
  } catch (error) {
    console.error('Error adding task:', error);
    return { success: false, error: error.message };
  }
});

/**
 * Undo last task completion
 */
const completionHistory = [];
const MAX_HISTORY = 10;

ipcMain.handle('undo-task-completion', async (event, { taskText, sourceFile, lineNumber }) => {
  try {
    // This would restore the task to its original location
    // For now, just return success - full implementation would track more state
    return {
      success: true,
      message: 'Undo functionality coming soon'
    };
  } catch (error) {
    return {
      success: false,
      error: error.message
    };
  }
});

/**
 * Get all tasks with due dates for calendar view (next 4 weeks)
 */
ipcMain.handle('get-calendar-tasks', async () => {
  try {
    const taskFiles = [
      'Recruiting & Hiring.md',
      'Strategic Planning.md',
      'Tech & Product.md',
      'Operations & Partnerships.md',
      'Marketing & Communications.md',
      'International.md',
      'People & Talent.md',
      'Professional Growth.md',
      'Admin.md',
      'Personal.md',
      'Backlog.md'
    ];
    
    const today = new Date();
    today.setHours(0, 0, 0, 0);
    
    const fourWeeksFromNow = new Date(today);
    fourWeeksFromNow.setDate(fourWeeksFromNow.getDate() + 28);
    
    const allTasks = [];
    
    // Read all task files
    for (const fileName of taskFiles) {
      const filePath = path.join(OBSIDIAN_PATH, 'To-Dos', fileName);
      
      try {
        const content = await fs.readFile(filePath, 'utf-8');
        const lines = content.split('\n');
        
        for (let i = 0; i < lines.length; i++) {
          const line = lines[i];
          
          // Skip if not a task
          if (!line.trim().startsWith('- [')) continue;
          
          // Skip completed tasks (marked with 🗑️)
          if (line.includes('🗑️')) continue;
          
          // Extract due date - Format: 📅 YYYY-MM-DD
          const dateMatch = line.match(/📅\s*(\d{4}-\d{2}-\d{2})/);
          if (!dateMatch) continue;
          
          const dueDate = dateMatch[1];
          const dueDateObj = new Date(dueDate + 'T00:00:00');
          
          // Only include tasks within next 4 weeks
          if (dueDateObj < today || dueDateObj > fourWeeksFromNow) continue;
          
          // Parse task metadata
          const task = {
            description: line.replace(/^-\s*\[[x\s]\]\s*/, '').replace(/📅[^🔥⏸️👤📁#\n]*/g, '').trim(),
            dueDate: dueDate,
            priority: line.includes('🔥'),
            waiting: line.includes('⏸️') || line.includes('[x]'),
            sourceFile: fileName.replace('.md', ''),
            category: null,
            assignees: []
          };
          
          // Extract category
          const categoryMatch = line.match(/📁\s*([^🔥⏸️👤📅#\n]+)/);
          if (categoryMatch) {
            task.category = categoryMatch[1].trim();
          }
          
          // Extract assignees - Format 1: [[Name @alias]]
          const wikiLinkMatches = line.matchAll(/\[\[([^\]]+?)\s+@(\w+)\]\]/g);
          for (const match of wikiLinkMatches) {
            task.assignees.push({
              name: match[1],
              alias: match[2]
            });
          }
          
          // Extract assignees - Format 2: 👤 @alias
          const aliasMatches = line.matchAll(/👤\s*@(\w+)/g);
          for (const match of aliasMatches) {
            task.assignees.push({
              name: `@${match[1]}`,
              alias: match[1]
            });
          }
          
          allTasks.push(task);
        }
      } catch (error) {
        console.error(`Error reading ${fileName}:`, error);
      }
    }
    
    // Group tasks by week
    const tasksByWeek = {};
    
    allTasks.forEach(task => {
      const taskDate = new Date(task.dueDate + 'T00:00:00');
      const daysDiff = Math.floor((taskDate - today) / (1000 * 60 * 60 * 24));
      
      let weekLabel;
      if (daysDiff < 0) {
        weekLabel = '⚠️ Overdue';
      } else if (daysDiff === 0) {
        weekLabel = '📍 Today';
      } else if (daysDiff <= 7) {
        weekLabel = '📅 This Week';
      } else if (daysDiff <= 14) {
        weekLabel = '📅 Next Week';
      } else if (daysDiff <= 21) {
        weekLabel = '📅 Week 3';
      } else {
        weekLabel = '📅 Week 4';
      }
      
      if (!tasksByWeek[weekLabel]) {
        tasksByWeek[weekLabel] = [];
      }
      
      tasksByWeek[weekLabel].push(task);
    });
    
    return {
      success: true,
      tasks: tasksByWeek
    };
  } catch (error) {
    console.error('Error getting calendar tasks:', error);
    return {
      success: false,
      error: error.message
    };
  }
});

// ── Voice to Note IPC Handlers ──────────────────────────────────────────────

const { execFile } = require('child_process');
const SCRIPTS_DIR = path.join(__dirname, 'obsidian-scripts');
const TEMP_AUDIO_DIR = path.join(__dirname, 'temp-audio');

function runPythonScript(scriptName, args) {
  return new Promise((resolve) => {
    // Ensure Homebrew paths are available
    const env = {
      ...process.env,
      PATH: `/opt/homebrew/bin:/usr/local/bin:${process.env.PATH}`
    };
    
    execFile('arch', ['-arm64', 'python3', path.join(SCRIPTS_DIR, scriptName), ...args], { timeout: 600000, env }, (err, stdout, stderr) => {
      // Always log stderr if present (contains fallback messages)
      if (stderr) {
        console.log(`[${scriptName}] stderr:`, stderr);
      }
      
      if (err) {
        console.error(`[${scriptName}] error:`, err.message);
        console.error(`[${scriptName}] stderr:`, stderr);
        resolve({ success: false, error: err.message, stderr });
      } else {
        try {
          const result = JSON.parse(stdout.trim());
          console.log(`[${scriptName}] result:`, result);
          // Include stderr in result for debugging
          if (stderr && result.success === false) {
            result.stderr = stderr;
          }
          resolve(result);
        } catch (e) {
          console.error(`[${scriptName}] JSON parse error:`, e.message);
          console.error(`[${scriptName}] stdout:`, stdout);
          resolve({ success: false, error: `Bad JSON from ${scriptName}: ${stdout}`, stderr });
        }
      }
    });
  });
}

// Save audio blob → temp file → transcribe
ipcMain.handle('transcribe-voice-recording', async (event, { audioData, sessionId }) => {
  try {
    console.log('[Voice Note] Starting transcription for session:', sessionId);
    await fs.mkdir(TEMP_AUDIO_DIR, { recursive: true });
    const tempPath = path.join(TEMP_AUDIO_DIR, `${sessionId}.webm`);
    console.log('[Voice Note] Saving audio to:', tempPath);
    await fs.writeFile(tempPath, Buffer.from(audioData));
    console.log('[Voice Note] Audio saved, file size:', (await fs.stat(tempPath)).size, 'bytes');

    // Call Python transcription script directly (handles yap with explicit paths)
    console.log('[Voice Note] Calling transcribe-audio.py...');
    const result = await runPythonScript('transcribe-audio.py', [tempPath]);
    console.log('[Voice Note] Transcription result:', result.success ? `SUCCESS (${result.provider})` : 'FAILED');
    if (!result.success) {
      console.error('[Voice Note] Error:', result.error);
    }
    if (result.success) result.tempFilePath = tempPath;
    return result;
    
  } catch (err) {
    console.error('[Voice Note] Exception:', err);
    return { success: false, error: err.message };
  }
});

// AI cleanup
ipcMain.handle('cleanup-transcription', async (event, { rawText, intensity, diarized }) => {
  const args = [rawText, intensity || 'standard'];
  if (diarized) args.push('--diarized');
  return runPythonScript('cleanup-transcription.py', args);
});

// Save voice note to Obsidian
ipcMain.handle('save-voice-note', async (event, { filename, content, keepAudio, tempFilePath, sessionId, frontmatter }) => {
  const args = [
    filename,
    content,
    OBSIDIAN_PATH,
    keepAudio ? '1' : '0',
    tempFilePath || ''
  ];
  if (frontmatter) {
    args.push('--frontmatter', JSON.stringify(frontmatter));
  }
  const result = await runPythonScript('save-voice-note.py', args);
  return result;
});

// Discard — delete temp audio file
ipcMain.handle('discard-voice-recording', async (event, { tempFilePath }) => {
  try {
    if (tempFilePath) await fs.unlink(tempFilePath).catch(() => {});
    return { success: true };
  } catch (err) {
    return { success: false, error: err.message };
  }
});

// Cleanup temp audio files older than 24 hours (runs on startup)
ipcMain.handle('cleanup-temp-audio', async () => {
  try {
    const files = await fs.readdir(TEMP_AUDIO_DIR).catch(() => []);
    const cutoff = Date.now() - 24 * 60 * 60 * 1000;
    let deleted = 0;
    for (const file of files) {
      if (!file.endsWith('.webm') && !file.endsWith('.wav')) continue;
      const fp = path.join(TEMP_AUDIO_DIR, file);
      const stat = await fs.stat(fp).catch(() => null);
      if (stat && stat.mtimeMs < cutoff) {
        await fs.unlink(fp).catch(() => {});
        deleted++;
      }
    }
    return { success: true, deleted };
  } catch (err) {
    return { success: false, error: err.message };
  }
});

// ============================================================================
// Audio File Upload & Transcription
// ============================================================================

// Select audio file via native dialog
ipcMain.handle('select-audio-file', async () => {
  const { dialog } = require('electron');
  const result = await dialog.showOpenDialog(mainWindow, {
    title: 'Select Audio File',
    filters: [
      { name: 'Audio Files', extensions: ['m4a', 'mp3', 'mp4', 'wav', 'ogg', 'webm'] }
    ],
    properties: ['openFile']
  });
  if (result.canceled || !result.filePaths.length) return { success: false };
  const filePath = result.filePaths[0];
  const stat = await fs.stat(filePath);
  return { success: true, filePath, name: path.basename(filePath), size: stat.size };
});

// Transcribe an uploaded audio file with optional diarization
let activeTranscriptionProcess = null;

ipcMain.handle('transcribe-audio-file', async (event, { filePath, diarize, numSpeakers }) => {
  const { spawn } = require('child_process');
  const scriptPath = path.join(SCRIPTS_DIR, 'transcribe-file.py');
  const args = ['--file', filePath];
  if (!diarize) args.push('--no-diarize');
  if (numSpeakers) args.push('--num-speakers', String(numSpeakers));

  return new Promise((resolve) => {
    const env = { ...process.env, PATH: `/opt/homebrew/bin:/usr/local/bin:${process.env.PATH}` };
    console.log('[transcribe-file] spawning:', scriptPath, args);
    const proc = spawn('arch', ['-arm64', 'python3', scriptPath, ...args], { env });
    activeTranscriptionProcess = proc;

    let lastLine = '';
    let stderrBuf = '';
    let stdoutBuf = '';

    proc.stdout.on('data', (data) => {
      stdoutBuf += data.toString();
      const lines = stdoutBuf.split('\n');
      stdoutBuf = lines.pop();
      for (const line of lines) {
        if (!line.trim()) continue;
        try {
          const parsed = JSON.parse(line);
          if (parsed.stage) {
            mainWindow.webContents.send('transcription-progress', parsed);
          } else {
            lastLine = line;
          }
        } catch (e) {
          lastLine = line;
        }
      }
    });

    proc.stderr.on('data', (data) => {
      stderrBuf += data.toString();
      console.log('[transcribe-file] stderr:', data.toString().trim());
    });

    proc.on('close', (code) => {
      activeTranscriptionProcess = null;
      // Flush any remaining buffered stdout
      if (stdoutBuf.trim()) {
        try {
          const parsed = JSON.parse(stdoutBuf.trim());
          if (!parsed.stage) lastLine = stdoutBuf.trim();
        } catch (e) {
          lastLine = stdoutBuf.trim();
        }
      }
      console.log('[transcribe-file] exit code:', code);
      if (lastLine) {
        try { resolve(JSON.parse(lastLine)); } catch (e) { resolve({ success: false, error: lastLine }); }
      } else {
        const errDetail = stderrBuf.trim() || `Process exited with code ${code}`;
        resolve({ success: false, error: errDetail });
      }
    });

    proc.on('error', (err) => {
      activeTranscriptionProcess = null;
      console.log('[transcribe-file] spawn error:', err.message);
      resolve({ success: false, error: err.message });
    });
  });
});

// Cancel active transcription
ipcMain.handle('cancel-file-transcription', async () => {
  if (activeTranscriptionProcess) {
    activeTranscriptionProcess.kill('SIGTERM');
    activeTranscriptionProcess = null;
  }
  return { success: true };
});

// Generate executive summary for a meeting transcript
ipcMain.handle('generate-executive-summary', async (event, { cleanedTranscript, meetingTitleHint }) => {
  return runPythonScript('generate-executive-summary.py', [cleanedTranscript, meetingTitleHint || '']);
});

// Search Obsidian meeting notes for a matching note
ipcMain.handle('search-obsidian-meeting-notes', async (event, { recordingDate, keywords }) => {
  return runPythonScript('obsidian-meeting-search.py', [OBSIDIAN_PATH, recordingDate || '', JSON.stringify(keywords || [])]);
});

// Append transcript + executive summary to an existing meeting note
ipcMain.handle('append-to-meeting-note', async (event, { targetPath, transcriptContent, executiveSummary }) => {
  try {
    const fullPath = path.join(OBSIDIAN_PATH, targetPath);
    let content = await fs.readFile(fullPath, 'utf-8');
    const appendContent = [
      '\n\n---\n',
      executiveSummary ? `## Executive Summary\n\n${executiveSummary}\n\n` : '',
      `## Transcript\n\n${transcriptContent}\n`
    ].join('');
    content += appendContent;
    await fs.writeFile(fullPath, content, 'utf-8');
    return { success: true, path: targetPath };
  } catch (err) {
    return { success: false, error: err.message };
  }
});


// ============================================================================
// Today's Tasks Tab - Priority Queue System
// ============================================================================

/**
 * Load and score all tasks from all category files in Obsidian/To-Dos/
 * Returns scored and sorted tasks ready for display
 */
ipcMain.handle('load-todays-priorities', async (event, { limit = 40 }) => {
  try {
    const todosDir = path.join(OBSIDIAN_PATH, 'To-Dos');
    const taskFiles = [
      'Recruiting & Hiring.md',
      'Strategic Planning.md',
      'Tech & Product.md',
      'Operations & Partnerships.md',
      'Marketing & Communications.md',
      'International.md',
      'People & Talent.md',
      'Professional Growth.md',
      'Admin.md',
      'Personal.md',
      'Backlog.md'
    ];
    
    const tasks = [];
    
    // Category weights (from task_prioritizer.py)
    const CATEGORY_WEIGHTS = {
      'Recruiting & Hiring': 10,
      'Strategic Planning': 9,
      'Tech & Product': 8,
      'People & Talent': 7,
      'Operations & Partnerships': 5,
      'Marketing & Communications': 4,
      'International': 4,
      'Personal': 4,
      'Professional Growth': 3,
      'Admin': 3,
      'Backlog': 1
    };
    
    // Read all task files
    for (const fileName of taskFiles) {
      const filePath = path.join(todosDir, fileName);
      const category = fileName.replace('.md', '');
      
      try {
        const content = await fs.readFile(filePath, 'utf-8');
        const lines = content.split('\n');
        
        let currentSection = '';
        
        for (let i = 0; i < lines.length; i++) {
          const line = lines[i];
          
          // Track sections
          if (line.startsWith('## ')) {
            currentSection = line.replace(/^## /, '').trim();
            continue;
          }
          
          // Skip non-task lines
          if (!line.trim().startsWith('- [')) continue;
          
          // Skip completed tasks
          if (line.includes('✅') || line.includes('🗑️')) continue;
          
          const isTicked = line.includes('- [x]');
          const taskText = line.replace(/^- \[[x ]\] /, '').trim();
          
          // Parse metadata
          const isUrgent = taskText.includes('🔥');
          const isImportant = taskText.includes('🔔');
          const isWaiting = taskText.includes('⏸️') || isTicked;
          
          // Extract due date
          let dueDate = null;
          let daysUntilDue = null;
          const dateMatch = taskText.match(/📅\s*(\d{4}-\d{2}-\d{2})/);
          if (dateMatch) {
            dueDate = dateMatch[1];
            const dueDateObj = new Date(dueDate + 'T00:00:00');
            const today = new Date();
            today.setHours(0, 0, 0, 0);
            daysUntilDue = Math.floor((dueDateObj - today) / (1000 * 60 * 60 * 24));
          }
          
          // Extract assignees
          const assignees = [];
          const wikiLinkMatches = taskText.matchAll(/\[\[([^\]]+?)\s+@(\w+)\]\]/g);
          for (const match of wikiLinkMatches) {
            assignees.push({ name: match[1], alias: match[2] });
          }
          const aliasMatches = taskText.matchAll(/👤\s*@(\w+)/g);
          for (const match of aliasMatches) {
            assignees.push({ name: `@${match[1]}`, alias: match[1] });
          }
          
          // Calculate score (from task_prioritizer.py logic)
          let score = 0;
          
          // Base category weight
          score += CATEGORY_WEIGHTS[category] || 5;
          
          // Urgency bonus
          if (isUrgent) {
            score += 20;  // 🔥 Urgent
          } else if (isImportant) {
            score += 10;  // 🔔 Important
          }
          
          // Due date bonuses
          if (daysUntilDue !== null) {
            if (daysUntilDue < 0) {
              score += 40; // Overdue
            } else if (daysUntilDue === 0) {
              score += 30; // Due today
            } else if (daysUntilDue <= 3) {
              score += 20; // Due within 3 days
            } else if (daysUntilDue <= 7) {
              score += 10; // Due within 7 days
            }
          }
          
          // Person-based bonuses
          for (const assignee of assignees) {
            const name = assignee.name.toLowerCase();
            const alias = assignee.alias.toLowerCase();
            
            // Escalation weighting by who the task is with. Real names/aliases
            // live in people.config.json (gitignored) — see the example file.
            if (PEOPLE.skip.includes(alias) || PEOPLE.skip.includes(name)) {
              score += 15;   // skip-level / senior leader
            } else if (PEOPLE.manager.includes(alias) || PEOPLE.manager.includes(name)) {
              score += 10;   // your manager
            } else if (PEOPLE.directs.includes(alias) || PEOPLE.directs.includes(name)) {
              score += 5;    // your team
            }
          }
          
          // Clean task text for display
          let cleanText = taskText
            .replace(/👤\s*\[\[([^\]]+?)\s+@\w+\]\]/g, '')
            .replace(/👤\s*@\w+/g, '')
            .replace(/📅\s*\d{4}-\d{2}-\d{2}/g, '')
            .replace(/📅\s*OVERDUE/g, '')
            .replace(/🔥/g, '')
            .replace(/🔔/g, '')
            .replace(/⏸️.*$/g, '')
            .replace(/→\s*\[\[Projects\/[^\]]+\]\]/g, '')
            .replace(/\s+/g, ' ')
            .trim();
          
          tasks.push({
            lineNumber: i,
            originalLine: line,
            cleanText,
            section: currentSection,
            category,
            sourceFile: fileName,
            isUrgent,
            isImportant,
            isWaiting,
            isTicked,
            dueDate,
            daysUntilDue,
            assignees,
            score
          });
        }
      } catch (error) {
        console.error(`Error reading ${fileName}:`, error);
      }
    }
    
    // Sort by score (highest first)
    tasks.sort((a, b) => b.score - a.score);
    
    // Return top N tasks
    const topTasks = tasks.slice(0, limit);
    
    return {
      success: true,
      tasks: topTasks,
      totalAvailable: tasks.length
    };
    
  } catch (error) {
    console.error('Error loading todays priorities:', error);
    return {
      success: false,
      error: error.message,
      tasks: [],
      totalAvailable: 0
    };
  }
});

/**
 * Update a task in Today's Priorities.md
 */
ipcMain.handle('update-task-in-priorities', async (event, { lineNumber, newLine }) => {
  try {
    const prioritiesPath = path.join(OBSIDIAN_PATH, "Today's Priorities.md");
    const content = await fs.readFile(prioritiesPath, 'utf-8');
    const lines = content.split('\n');
    
    if (lineNumber < 0 || lineNumber >= lines.length) {
      return { success: false, error: 'Invalid line number' };
    }
    
    lines[lineNumber] = newLine;
    await fs.writeFile(prioritiesPath, lines.join('\n'), 'utf-8');
    
    return { success: true };
  } catch (error) {
    return { success: false, error: error.message };
  }
});

/**
 * Complete a task from category files - remove from source file, add to daily note
 */
ipcMain.handle('complete-task-from-priorities', async (event, { lineNumber, sourceFile }) => {
  try {
    // Read source file
    const sourceFilePath = path.join(OBSIDIAN_PATH, 'To-Dos', sourceFile);
    const sourceContent = await fs.readFile(sourceFilePath, 'utf-8');
    const sourceLines = sourceContent.split('\n');
    
    const taskLine = sourceLines[lineNumber];
    if (!taskLine || !taskLine.includes('- [')) {
      return { success: false, error: 'Not a valid task line' };
    }
    
    // Extract task text
    const taskText = taskLine
      .replace(/^- \[[x ]\] /, '')
      .replace(/🗑️/g, '')
      .trim();
    
    // Remove from source file
    sourceLines.splice(lineNumber, 1);
    await fs.writeFile(sourceFilePath, sourceLines.join('\n'), 'utf-8');
    
    // Add to today's daily note Done Today section
    const today = new Date().toISOString().split('T')[0];
    const dailyNotePath = path.join(OBSIDIAN_PATH, 'Daily Notes', `${today}.md`);
    
    let dailyNoteContent = '';
    try {
      dailyNoteContent = await fs.readFile(dailyNotePath, 'utf-8');
    } catch (err) {
      // Daily note doesn't exist yet - create it
      dailyNoteContent = `# ${new Date().toLocaleDateString('en-US', { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' })}\n\n## ✅ Done Today\n`;
    }
    
    const completedTask = `- ✅ ${taskText}`;
    
    // Find Done Today section
    const doneSectionMatch = dailyNoteContent.match(/##\s*✅\s*Done Today/i);
    
    if (doneSectionMatch) {
      // Add after the Done Today header
      const insertPos = doneSectionMatch.index + doneSectionMatch[0].length;
      const nextNewline = dailyNoteContent.indexOf('\n', insertPos);
      if (nextNewline !== -1) {
        dailyNoteContent = 
          dailyNoteContent.substring(0, nextNewline + 1) +
          completedTask + '\n' +
          dailyNoteContent.substring(nextNewline + 1);
      }
    } else {
      // Add Done Today section at the end
      if (!dailyNoteContent.endsWith('\n')) {
        dailyNoteContent += '\n';
      }
      dailyNoteContent += `\n## ✅ Done Today\n${completedTask}\n`;
    }
    
    await fs.writeFile(dailyNotePath, dailyNoteContent, 'utf-8');
    
    return {
      success: true,
      taskText: taskText
    };
    
  } catch (error) {
    console.error('Error completing task from priorities:', error);
    return {
      success: false,
      error: error.message
    };
  }
});

/**
 * Toggle tick status for a task in its source category file
 */
ipcMain.handle('toggle-task-tick-in-category', async (event, { lineNumber, sourceFile }) => {
  try {
    const sourceFilePath = path.join(OBSIDIAN_PATH, 'To-Dos', sourceFile);
    const content = await fs.readFile(sourceFilePath, 'utf-8');
    const lines = content.split('\n');
    
    if (lineNumber < 0 || lineNumber >= lines.length) {
      return { success: false, error: 'Invalid line number' };
    }
    
    const line = lines[lineNumber];
    if (!line.includes('- [')) {
      return { success: false, error: 'Not a task line' };
    }
    
    // Toggle checkbox
    if (line.includes('- [ ]')) {
      lines[lineNumber] = line.replace('- [ ]', '- [x]');
    } else if (line.includes('- [x]')) {
      lines[lineNumber] = line.replace('- [x]', '- [ ]');
    }
    
    await fs.writeFile(sourceFilePath, lines.join('\n'), 'utf-8');
    
    return { success: true };
  } catch (error) {
    return { success: false, error: error.message };
  }
});

// ============================================================================
// Tasks Tab Redesign — Field Update, Pause Toggle, Inline Add
// ============================================================================

ipcMain.handle('update-task-field', async (event, { originalLine, sourceFile, fieldType, newValue }) => {
  try {
    const { applyUrgencyTransform, applyDueDateTransform, applyAssigneeTransform, applyTaskTextTransform, applyProjectTransform } = require('./tasks-logic');
    const filePath = path.join(OBSIDIAN_PATH, 'To-Dos', sourceFile);
    const content = await fs.readFile(filePath, 'utf-8');
    const lines = content.split('\n');
    const idx = lines.findIndex(l => l === originalLine);
    if (idx === -1) {
      return { success: false, error: `Line not found in ${sourceFile}` };
    }
    let newLine;
    if (fieldType === 'urgency') {
      newLine = applyUrgencyTransform(lines[idx], newValue);
    } else if (fieldType === 'dueDate') {
      newLine = applyDueDateTransform(lines[idx], newValue);
    } else if (fieldType === 'assignee') {
      newLine = applyAssigneeTransform(lines[idx], JSON.parse(newValue));
    } else if (fieldType === 'taskText') {
      newLine = applyTaskTextTransform(lines[idx], newValue);
    } else if (fieldType === 'project') {
      newLine = applyProjectTransform(lines[idx], newValue);
    } else {
      return { success: false, error: `Unknown fieldType: ${fieldType}` };
    }
    lines[idx] = newLine;
    await fs.writeFile(filePath, lines.join('\n'), 'utf-8');
    return { success: true, newLine };
  } catch (error) {
    return { success: false, error: error.message };
  }
});

ipcMain.handle('toggle-paused', async (event, { originalLine, sourceFile, currentlyPaused }) => {
  try {
    const { applyPausedTransform } = require('./tasks-logic');
    const filePath = path.join(OBSIDIAN_PATH, 'To-Dos', sourceFile);
    const content = await fs.readFile(filePath, 'utf-8');
    const lines = content.split('\n');
    const idx = lines.findIndex(l => l === originalLine);
    if (idx === -1) {
      return { success: false, error: `Line not found in ${sourceFile}` };
    }
    const newLine = applyPausedTransform(lines[idx], !currentlyPaused);
    lines[idx] = newLine;
    await fs.writeFile(filePath, lines.join('\n'), 'utf-8');
    return { success: true, newLine };
  } catch (error) {
    return { success: false, error: error.message };
  }
});

ipcMain.handle('add-task-inline', async (event, { taskLine, sourceFile }) => {
  try {
    const filePath = path.join(OBSIDIAN_PATH, 'To-Dos', sourceFile);
    const content = await fs.readFile(filePath, 'utf-8');
    const lines = content.split('\n');
    // Find the last non-empty line index
    let lastNonEmpty = lines.length - 1;
    while (lastNonEmpty >= 0 && lines[lastNonEmpty].trim() === '') {
      lastNonEmpty--;
    }
    // Insert taskLine after the last non-empty line (before trailing blank lines)
    lines.splice(lastNonEmpty + 1, 0, taskLine);
    await fs.writeFile(filePath, lines.join('\n'), 'utf-8');
    return { success: true };
  } catch (error) {
    return { success: false, error: error.message };
  }
});
