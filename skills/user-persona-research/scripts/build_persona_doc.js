#!/usr/bin/env node
/**
 * build_persona_doc.js — parameterized User Persona document builder.
 *
 * Usage:
 *   node build_persona_doc.js <input.json> <output.docx>
 *
 * Requires: docx (npm install -g docx)
 *
 * Input JSON schema (see assets/example_payload.json for a populated example):
 *
 * {
 *   "title": "USER PERSONAS RESEARCH",
 *   "subtitle": "Market name + Geo (e.g. 'Premium jewelry in Ukraine')",
 *   "subline": "Segment + categories (one-liner shown under subtitle)",
 *   "date_line": "Date + persona count (e.g. 'May 2026 • 6 clusters')",
 *   "language": "ru" | "uk" | "en" | ... (optional, informational only),
 *   "accent_color": "D4AF37" (optional, hex without #; defaults to gold),
 *
 *   "executive_summary": [
 *     { "type": "para", "runs": [
 *         { "text": "Market context. ", "bold": true },
 *         { "text": "Long paragraph text..." },
 *         { "text": "italic snippet", "italics": true }
 *     ]},
 *     { "type": "bullets", "items": ["bullet 1", "bullet 2", "bullet 3"] },
 *     { "type": "para", "runs": [{"text": "Plain paragraph"}] }
 *   ],
 *
 *   "summary_table": {
 *     "headers": ["Cluster", "Dominant emotion", "Key trigger"],
 *     "rows": [
 *       ["1. «Я заслужила»", "Self-reward", "Promotion, divorce, milestone"],
 *       ...
 *     ]
 *   },
 *
 *   "personas": [
 *     {
 *       "name": "CLUSTER 1: «Я заслужила» (The Earned-It Self-Rewarder)",
 *       "profile_bullets": ["Bullet 1", "Bullet 2", ...],
 *       "voices": [
 *         { "text": "Quote text", "attribution": "Name / Source desc",
 *           "source": "domain.com or short URL" }
 *       ],
 *       "language_bank": {
 *         "fears": ["Fear phrase 1", "Fear phrase 2", ...],
 *         "objections": ["Objection 1", "Objection 2", ...],
 *         "converts": ["Lever 1", "Lever 2", ...]
 *       },
 *       "creative_directions": {
 *         "visual_style": "Paragraph text",
 *         "narrative_angle": "Paragraph text",
 *         "hook_approach": "Paragraph text"
 *       }
 *     }
 *   ],
 *
 *   "sources": [
 *     {
 *       "section": "1. Brand sites and competitors",
 *       "links": [
 *         { "url": "https://...", "label": "Short descriptive label" },
 *         ...
 *       ]
 *     }
 *   ],
 *
 *   "limitations": "Optional paragraph about what was blocked / JS-rendered / unavailable."
 * }
 */

const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell,
  Header, Footer, AlignmentType, PageOrientation, LevelFormat,
  ExternalHyperlink, HeadingLevel, BorderStyle, WidthType, ShadingType,
  PageNumber, PageBreak
} = require("docx");

// ---------- CLI ----------
const [, , inputPath, outputPath] = process.argv;
if (!inputPath || !outputPath) {
  console.error("Usage: node build_persona_doc.js <input.json> <output.docx>");
  process.exit(1);
}
const data = JSON.parse(fs.readFileSync(path.resolve(inputPath), "utf8"));
const ACCENT = (data.accent_color || "D4AF37").replace(/^#/, "");
const ACCENT_LIGHT = lighten(ACCENT);

function lighten(hex) {
  // crude "tint" — used for table headers
  const r = parseInt(hex.slice(0, 2), 16);
  const g = parseInt(hex.slice(2, 4), 16);
  const b = parseInt(hex.slice(4, 6), 16);
  const mix = (c) => Math.round(c + (255 - c) * 0.75);
  return [mix(r), mix(g), mix(b)].map((c) => c.toString(16).padStart(2, "0")).join("").toUpperCase();
}

// ---------- Style helpers ----------
const BORDER = { style: BorderStyle.SINGLE, size: 4, color: "CCCCCC" };
const CELL_BORDERS = { top: BORDER, bottom: BORDER, left: BORDER, right: BORDER };
const CELL_MARGINS = { top: 100, bottom: 100, left: 140, right: 140 };

function H1(text) {
  return new Paragraph({
    heading: HeadingLevel.HEADING_1,
    children: [new TextRun({ text, bold: true, size: 36, color: "1A1A1A" })],
    spacing: { before: 480, after: 240 },
  });
}
function H3(text) {
  return new Paragraph({
    heading: HeadingLevel.HEADING_3,
    children: [new TextRun({ text, bold: true, size: 24, color: "333333" })],
    spacing: { before: 240, after: 120 },
  });
}
function runFrom(spec) {
  // accepts a string or { text, bold, italics, color }
  if (typeof spec === "string") return new TextRun({ text: spec });
  return new TextRun({
    text: spec.text || "",
    bold: !!spec.bold,
    italics: !!spec.italics,
    color: spec.color || undefined,
    size: spec.size || undefined,
  });
}
function Body(runs, opts = {}) {
  if (typeof runs === "string") runs = [new TextRun({ text: runs })];
  else if (Array.isArray(runs) && runs.length && !runs[0].constructor) {
    // array of plain objects
    runs = runs.map(runFrom);
  } else if (Array.isArray(runs)) {
    runs = runs.map((r) => (r instanceof TextRun ? r : runFrom(r)));
  }
  return new Paragraph({ children: runs, spacing: { after: 120 }, ...opts });
}
function Bullet(text) {
  return new Paragraph({
    numbering: { reference: "bullets", level: 0 },
    children: [new TextRun({ text })],
    spacing: { after: 80 },
  });
}
function QuoteBlock({ text, attribution, source }) {
  return [
    new Paragraph({
      children: [new TextRun({ text: `«${text}»`, italics: true, color: "444444" })],
      indent: { left: 360 },
      spacing: { before: 120, after: 40 },
      border: { left: { style: BorderStyle.SINGLE, size: 12, color: ACCENT, space: 12 } },
    }),
    new Paragraph({
      children: [
        new TextRun({ text: `— ${attribution}`, color: "666666", size: 20 }),
        ...(source ? [new TextRun({ text: `  (${source})`, color: "888888", size: 18 })] : []),
      ],
      indent: { left: 360 },
      spacing: { after: 180 },
    }),
  ];
}
function Cell(text, opts = {}) {
  const isHeader = opts.header;
  return new TableCell({
    borders: CELL_BORDERS,
    width: { size: opts.width, type: WidthType.DXA },
    shading: { fill: isHeader ? ACCENT_LIGHT : "FFFFFF", type: ShadingType.CLEAR },
    margins: CELL_MARGINS,
    children: (Array.isArray(text) ? text : [text]).map((t) =>
      new Paragraph({
        children: [new TextRun({ text: t, bold: isHeader, size: isHeader ? 22 : 20 })],
        spacing: { after: 40 },
      })
    ),
  });
}
function LangTable(fears, objections, converts) {
  const colW = 3120;
  return new Table({
    width: { size: 9360, type: WidthType.DXA },
    columnWidths: [colW, colW, colW],
    rows: [
      new TableRow({
        tableHeader: true,
        children: [
          Cell("Fear Phrases", { width: colW, header: true }),
          Cell("Objections", { width: colW, header: true }),
          Cell("What Converts Them", { width: colW, header: true }),
        ],
      }),
      ...Array.from({ length: Math.max(fears.length, objections.length, converts.length) }, (_, i) =>
        new TableRow({
          children: [
            Cell(fears[i] || "", { width: colW }),
            Cell(objections[i] || "", { width: colW }),
            Cell(converts[i] || "", { width: colW }),
          ],
        })
      ),
    ],
  });
}
function SummaryTable(headers, rows) {
  // 3 columns — proportions 1800 / 2600 / 4960 totalling 9360
  const colW = [1800, 2600, 4960];
  return new Table({
    width: { size: 9360, type: WidthType.DXA },
    columnWidths: colW,
    rows: [
      new TableRow({
        tableHeader: true,
        children: headers.map((h, i) => Cell(h, { width: colW[i], header: true })),
      }),
      ...rows.map((r) => new TableRow({
        children: r.map((c, i) => Cell(c, { width: colW[i] })),
      })),
    ],
  });
}
function SrcLink({ url, label }) {
  return new Paragraph({
    numbering: { reference: "bullets", level: 0 },
    children: [
      ...(label ? [new TextRun({ text: `${label} — ` })] : []),
      new ExternalHyperlink({
        children: [new TextRun({ text: url, style: "Hyperlink", color: "2A5DB0" })],
        link: url,
      }),
    ],
    spacing: { after: 60 },
  });
}

// ---------- ASSEMBLE CONTENT ----------
const children = [];

// Title page
children.push(
  new Paragraph({
    alignment: AlignmentType.CENTER,
    children: [new TextRun({ text: data.title || "USER PERSONAS RESEARCH", bold: true, size: 48, color: "1A1A1A" })],
    spacing: { before: 480, after: 120 },
  }),
  new Paragraph({
    alignment: AlignmentType.CENTER,
    children: [new TextRun({ text: data.subtitle || "", bold: true, size: 32, color: "8B6914" })],
    spacing: { after: 80 },
  }),
  new Paragraph({
    alignment: AlignmentType.CENTER,
    children: [new TextRun({ text: data.subline || "", size: 22, color: "666666" })],
    spacing: { after: 40 },
  }),
  new Paragraph({
    alignment: AlignmentType.CENTER,
    children: [new TextRun({ text: data.date_line || "", size: 22, color: "666666" })],
    spacing: { after: 360 },
  })
);

// EXECUTIVE SUMMARY
children.push(H1("EXECUTIVE SUMMARY"));
for (const block of data.executive_summary || []) {
  if (block.type === "para") {
    children.push(Body(block.runs.map(runFrom)));
  } else if (block.type === "bullets") {
    for (const item of block.items) children.push(Bullet(item));
  }
}

// Summary table
if (data.summary_table) {
  children.push(H3("Кратко: все персоны на одном экране"));
  children.push(SummaryTable(data.summary_table.headers, data.summary_table.rows));
}

children.push(new Paragraph({ children: [new PageBreak()] }));

// PERSONAS
for (const persona of data.personas || []) {
  children.push(H1(persona.name));

  // Profile
  children.push(H3("Profile"));
  for (const b of persona.profile_bullets || []) children.push(Bullet(b));

  // Real Voices
  children.push(H3("Real Voices"));
  for (const v of persona.voices || []) {
    children.push(...QuoteBlock(v));
  }

  // Language Bank
  children.push(H3("Language Bank"));
  const lb = persona.language_bank || { fears: [], objections: [], converts: [] };
  children.push(LangTable(lb.fears || [], lb.objections || [], lb.converts || []));

  // Creative Directions
  children.push(H3("Creative Directions"));
  const cd = persona.creative_directions || {};
  if (cd.visual_style) {
    children.push(Body([
      { text: "Visual style. ", bold: true },
      { text: cd.visual_style },
    ]));
  }
  if (cd.narrative_angle) {
    children.push(Body([
      { text: "Narrative angle. ", bold: true },
      { text: cd.narrative_angle },
    ]));
  }
  if (cd.hook_approach) {
    children.push(Body([
      { text: "Hook approach. ", bold: true },
      { text: cd.hook_approach },
    ]));
  }

  children.push(new Paragraph({ children: [new PageBreak()] }));
}

// SOURCE DIRECTORY
children.push(H1("SOURCE DIRECTORY"));
children.push(Body(
  `Все источники проверены на доступность на момент составления документа. Цитаты, ` +
  `использованные в разделах «Real Voices» персон, взяты непосредственно с источников ниже. ` +
  `Ни одной ссылки не выдумано — если источник был частично заблокирован, это указано в разделе «Ограничения» в конце.`
));

for (const section of data.sources || []) {
  children.push(H3(section.section));
  for (const link of section.links || []) {
    children.push(SrcLink(link));
  }
}

if (data.limitations) {
  children.push(H3("Ограничения исследования (transparency)"));
  children.push(Body(data.limitations));
}

// ---------- BUILD ----------
const doc = new Document({
  creator: "User Persona Research Skill",
  title: data.title || "User Personas Research",
  styles: {
    default: { document: { run: { font: "Arial", size: 22 } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { size: 36, bold: true, font: "Arial", color: "1A1A1A" },
        paragraph: { spacing: { before: 480, after: 240 }, outlineLevel: 0 } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { size: 28, bold: true, font: "Arial", color: "1A1A1A" },
        paragraph: { spacing: { before: 360, after: 180 }, outlineLevel: 1 } },
      { id: "Heading3", name: "Heading 3", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { size: 24, bold: true, font: "Arial", color: "333333" },
        paragraph: { spacing: { before: 240, after: 120 }, outlineLevel: 2 } },
    ],
  },
  numbering: {
    config: [
      {
        reference: "bullets",
        levels: [{
          level: 0, format: LevelFormat.BULLET, text: "•",
          alignment: AlignmentType.LEFT,
          style: { paragraph: { indent: { left: 720, hanging: 360 } } },
        }],
      },
    ],
  },
  sections: [{
    properties: {
      page: {
        size: { width: 12240, height: 15840 },
        margin: { top: 1440, right: 1440, bottom: 1440, left: 1440 },
      },
    },
    headers: {
      default: new Header({ children: [new Paragraph({
        alignment: AlignmentType.RIGHT,
        children: [new TextRun({ text: data.subtitle || "User Personas Research", size: 18, color: "888888" })],
      })] }),
    },
    footers: {
      default: new Footer({ children: [new Paragraph({
        alignment: AlignmentType.CENTER,
        children: [
          new TextRun({ text: "Page ", size: 18, color: "888888" }),
          new TextRun({ children: [PageNumber.CURRENT], size: 18, color: "888888" }),
        ],
      })] }),
    },
    children,
  }],
});

Packer.toBuffer(doc).then((buffer) => {
  fs.writeFileSync(path.resolve(outputPath), buffer);
  console.log(`Document written to ${outputPath}`);
}).catch((err) => {
  console.error("Failed to build document:", err);
  process.exit(1);
});
