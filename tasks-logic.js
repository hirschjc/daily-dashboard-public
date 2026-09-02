/**
 * tasks-logic.js
 * Pure logic functions for the Dashboard Tasks Tab Redesign.
 * Loadable via require('./tasks-logic') in Node.js (tests)
 * and via <script src="tasks-logic.js"> in Electron renderer.
 */

// ---------------------------------------------------------------------------
// cleanText derivation
// ---------------------------------------------------------------------------

function deriveCleanText(line) {
  return line
    .replace(/^- \[[x ]\] /, '')                              // strip checkbox
    .replace(/🔥|⏰|🦥|⚡/g, '')                              // strip urgency + quick-win emojis
    .replace(/👤\s*\[\[[^\]]+?\s+@\w+\]\]/g, '')              // strip [[Name @alias]] assignee refs
    .replace(/👤\s*@\w+/g, '')                                 // strip @alias assignee refs
    .replace(/📅\s*added:\s*\d{4}-\d{2}-\d{2}/g, '')          // strip added: date tag
    .replace(/📅\s*\d{4}-\d{2}-\d{2}/g, '')                   // strip due date tag
    .replace(/📅\s*OVERDUE/g, '')                              // strip OVERDUE marker
    .replace(/⏸️[^→\n]*/g, '')                                // strip paused marker + text
    .replace(/→\s*\[\[Projects\/[^\]]+\]\]/g, '')              // strip project links
    .replace(/\s+/g, ' ')
    .trim();
}

// ---------------------------------------------------------------------------
// urgencyFlag mapping
// ---------------------------------------------------------------------------

function urgencyFlagFromLine(line) {
  if (line.includes('🔥')) return 'urgent';
  if (line.includes('⏰') || line.includes('🔔')) return 'mild';
  if (line.includes('🦥')) return 'deprioritized';
  return 'normal';
}

// ---------------------------------------------------------------------------
// Task_Object builder
// ---------------------------------------------------------------------------

function buildTaskObject(raw) {
  const originalLine = raw.originalLine || '';

  // Parse dateAdded from `📅 added: YYYY-MM-DD`
  let dateAdded = null;
  const addedMatch = originalLine.match(/📅\s*added:\s*(\d{4}-\d{2}-\d{2})/);
  if (addedMatch) dateAdded = addedMatch[1];

  return {
    // Identity
    id: `${raw.sourceFile}::${raw.lineNumber}`,
    originalLine,
    lineNumber: raw.lineNumber,
    sourceFile: raw.sourceFile,
    category: raw.category,

    // Display
    cleanText: deriveCleanText(originalLine),
    score: raw.score != null ? raw.score : 0,

    // Urgency
    urgencyFlag: urgencyFlagFromLine(originalLine),

    // Quick Win
    isQuickWin: originalLine.includes('⚡'),

    // State
    isWaiting: raw.isWaiting || false,
    isTicked: raw.isTicked || false,

    // Due date
    dueDate: raw.dueDate || null,
    daysUntilDue: raw.daysUntilDue != null ? raw.daysUntilDue : null,

    // Assignees
    assignees: Array.isArray(raw.assignees) ? raw.assignees : [],

    // Date added
    dateAdded,
  };
}

// ---------------------------------------------------------------------------
// Category weights
// ---------------------------------------------------------------------------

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
  'Backlog': 1,
};

// ---------------------------------------------------------------------------
// Who counts as skip-level / manager / direct, for task scoring.
//
// Real aliases are NOT checked in — they're other people's data. Copy
// obsidian-scripts/people.config.example.json to people.config.json (gitignored)
// and fill in { "skip": [...], "manager": [...], "directs": [...] }.
// ---------------------------------------------------------------------------

function loadAliasGroups() {
  const empty = { skip: new Set(), manager: new Set(), directs: new Set() };
  try {
    const fs = require('fs');
    const path = require('path');
    const cfgPath = process.env.PEOPLE_CONFIG
      || path.join(__dirname, 'obsidian-scripts', 'people.config.json');
    if (!fs.existsSync(cfgPath)) return empty;
    const cfg = JSON.parse(fs.readFileSync(cfgPath, 'utf8'));
    const set = (xs) => new Set((xs || []).map((x) => String(x).toLowerCase()));
    return { skip: set(cfg.skip), manager: set(cfg.manager), directs: set(cfg.directs) };
  } catch (e) {
    return empty;
  }
}

const { skip: SKIP_ALIASES, manager: MANAGER_ALIASES, directs: DIRECT_ALIASES } =
  loadAliasGroups();

// ---------------------------------------------------------------------------
// Score computation
// ---------------------------------------------------------------------------

function computeScore(task) {
  let score = CATEGORY_WEIGHTS[task.category] != null ? CATEGORY_WEIGHTS[task.category] : 5;

  // Urgency bonus
  if (task.urgencyFlag === 'urgent')             score += 20;
  else if (task.urgencyFlag === 'mild')          score += 10;
  else if (task.urgencyFlag === 'deprioritized') score -= 10;

  // Due date bonus
  if (task.daysUntilDue !== null) {
    if      (task.daysUntilDue < 0)  score += 40;
    else if (task.daysUntilDue === 0) score += 30;
    else if (task.daysUntilDue <= 3)  score += 20;
    else if (task.daysUntilDue <= 7)  score += 10;
  }

  // Assignee bonus (additive per assignee, not capped)
  for (const a of task.assignees) {
    const alias = (a.alias || '').toLowerCase();
    const name  = (a.name  || '').toLowerCase();
    if (SKIP_ALIASES.has(alias)) {
      score += 15;
    } else if (MANAGER_ALIASES.has(alias)) {
      score += 10;
    } else if (DIRECT_ALIASES.has(alias)) {
      score += 5;
    }
  }

  return score;
}

// ---------------------------------------------------------------------------
// ScoringEngine
// ---------------------------------------------------------------------------

const ScoringEngine = {
  score(task) {
    // Returns a new object; never mutates input
    return { ...task, score: computeScore(task) };
  },
  scoreAll(tasks) {
    return tasks.map(t => this.score(t)).sort((a, b) => b.score - a.score);
  },
};

// ---------------------------------------------------------------------------
// Quick Win detection
// ---------------------------------------------------------------------------

const QUICK_WIN_VERBS = [
  'reply', 'send', 'schedule', 'read', 'check', 'fill out', 'fill in',
  'forward', 'confirm', 'respond', 'submit', 'add', 'update', 'click',
  'sign', 'approve', 'decline', 'review',
];

const QuickWinDetector = {
  isQuickWin(task) {
    if (task.isWaiting || task.isTicked) return false;
    if (task.isQuickWin) return true; // explicit ⚡ tag always wins

    const lower = (task.cleanText || '').toLowerCase();
    const startsWithVerb = QUICK_WIN_VERBS.some(
      v => lower.startsWith(v + ' ') || lower === v
    );
    return startsWithVerb && task.assignees.length === 0;
  },
};

// ---------------------------------------------------------------------------
// Writeback transform helpers
// ---------------------------------------------------------------------------

function insertBeforeFirstMetaEmoji(line, insertion) {
  const metaPattern = /👤|📅|⏸️|→/;
  const match = metaPattern.exec(line);
  if (!match) return line.trimEnd() + ' ' + insertion.trim();
  return line.slice(0, match.index) + insertion + line.slice(match.index);
}

function applyUrgencyTransform(line, newUrgencyFlag) {
  let result = line.replace(/🔥|⏰|🦥/g, '').replace(/\s+/g, ' ');
  if (newUrgencyFlag === 'urgent')             result = insertBeforeFirstMetaEmoji(result, '🔥 ');
  else if (newUrgencyFlag === 'mild')          result = insertBeforeFirstMetaEmoji(result, '⏰ ');
  else if (newUrgencyFlag === 'deprioritized') result = insertBeforeFirstMetaEmoji(result, '🦥 ');
  // 'normal' = no emoji, already stripped
  return result.trim();
}

function applyDueDateTransform(line, newDate) {
  if (newDate === null) {
    return line.replace(/\s*📅\s*\d{4}-\d{2}-\d{2}/g, '').replace(/\s+/g, ' ').trim();
  }
  if (/📅\s*\d{4}-\d{2}-\d{2}/.test(line)) {
    return line.replace(/📅\s*\d{4}-\d{2}-\d{2}/, `📅 ${newDate}`);
  }
  return line.trimEnd() + ` 📅 ${newDate}`;
}

function applyAssigneeTransform(line, newAssignees) {
  let result = line
    .replace(/👤\s*\[\[[^\]]+?\s+@\w+\]\]/g, '')
    .replace(/👤\s*@\w+/g, '')
    .replace(/\s+/g, ' ')
    .trim();
  if (newAssignees.length > 0) {
    const assigneeStr = newAssignees.map(a => `👤 [[${a.name} @${a.alias}]]`).join(' ');
    result = result.trimEnd() + ' ' + assigneeStr;
  }
  return result;
}

function applyPausedTransform(line, pause) {
  let result = line.replace(/\s*⏸️.*$/, '').trim();
  if (pause) {
    result = result.replace(/^- \[ \]/, '- [x]') + ' ⏸️';
  } else {
    result = result.replace(/^- \[x\]/, '- [ ]');
  }
  return result;
}

function applyTaskTextTransform(line, newText) {
  const checkboxMatch = line.match(/^(- \[[x ]\] )/);
  if (!checkboxMatch) return line;
  const prefix = checkboxMatch[1];
  const rest = line.slice(prefix.length);
  const metaPattern = /🔥|⏰|🦥|⚡|👤|📅|⏸️|→/;
  const metaMatch = metaPattern.exec(rest);
  const metaSuffix = metaMatch ? ' ' + rest.slice(metaMatch.index) : '';
  return prefix + newText + metaSuffix;
}

function applyProjectTransform(line, newProjectPath) {
  let result = line.replace(/\s*→\s*\[\[Projects\/[^\]]+\]\]/g, '').trim();
  if (newProjectPath) {
    result = result + ` → [[${newProjectPath}]]`;
  }
  return result;
}

// ---------------------------------------------------------------------------
// Exports — guard for Electron renderer where module may not exist
// ---------------------------------------------------------------------------

if (typeof module !== 'undefined') {
  module.exports = {
    deriveCleanText,
    urgencyFlagFromLine,
    buildTaskObject,
    CATEGORY_WEIGHTS,
    DIRECT_ALIASES,
    computeScore,
    ScoringEngine,
    QUICK_WIN_VERBS,
    QuickWinDetector,
    insertBeforeFirstMetaEmoji,
    applyUrgencyTransform,
    applyDueDateTransform,
    applyAssigneeTransform,
    applyPausedTransform,
    applyTaskTextTransform,
    applyProjectTransform,
  };
}
