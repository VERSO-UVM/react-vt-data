import fs from 'node:fs/promises';
import path from 'node:path';
import mammoth from 'mammoth';

import type { BlogChartSpec } from '../[slug]/BlogChart';

const CONTENT_DIR = path.join(
  process.cwd(),
  'src/app/resources/data-blog/content',
);

const ARTICLE_SECTIONS: Record<
  string,
  Array<{
    title: string;
    author: string;
    matches: (heading: string) => boolean;
  }>
> = {
  'northeast-kingdom-snapshot': [
    {
      title: 'Population Change',
      author: 'Braden Lynn',
      matches: (heading) => heading.startsWith('Population Change'),
    },
    {
      title: 'Housing',
      author: 'Caroline Neubauer',
      matches: (heading) => heading.startsWith('Housing Cost Burden'),
    },
    {
      title: 'Healthcare Access',
      author: 'Leah McMullen',
      matches: (heading) =>
        heading.startsWith('Disability Rates') ||
        heading.startsWith('Poverty Rates'),
    },
    {
      title: 'Education',
      author: 'Eva Fewell',
      matches: (heading) => heading.startsWith('Education Attainment Level'),
    },
  ],
};

function addSectionAuthors(html: string, slug: string): string {
  const sections = ARTICLE_SECTIONS[slug];
  if (!sections) return html;
  const addedSections = new Set<string>();

  return html.replace(/<h2>(.*?)<\/h2>/gi, (heading, innerHtml: string) => {
    const headingText = innerHtml.replace(/<[^>]+>/g, '').trim();
    const section = sections.find((candidate) =>
      candidate.matches(headingText),
    );
    const subsection = `<h3>${innerHtml}</h3>`;

    if (!section) return subsection;

    const sectionHeading = addedSections.has(section.title)
      ? ''
      : `<h2>${section.title}</h2><p class="section-author">By ${section.author}</p>`;
    addedSections.add(section.title);

    return `${sectionHeading}${subsection}`;
  });
}

// Opens all links in a new tab with appropriate security attributes.
function openLinksInNewTab(html: string): string {
  return html.replace(/<a\b([^>]*)>/gi, (_match, attributes: string) => {
    // Remove any existing target and rel attributes to avoid duplicates.
    const cleanAttributes = attributes
      .replace(/\s+target\s*=\s*("[^"]*"|'[^']*'|[^\s>]+)/gi, '')
      .replace(/\s+rel\s*=\s*("[^"]*"|'[^']*'|[^\s>]+)/gi, '');

    return `<a${cleanAttributes} target="_blank" rel="noopener noreferrer">`;
  });
}

// Converts a blog's content.docx (paragraphs, headings, links, lists)
// into HTML at build time, so authors can write in Word instead of JSX.
export async function loadBlogHtml(slug: string): Promise<string> {
  const docxPath = path.join(CONTENT_DIR, slug, 'content.docx');

  try {
    const buffer = await fs.readFile(docxPath);
    const { value } = await mammoth.convertToHtml({ buffer });

    return openLinksInNewTab(addSectionAuthors(value, slug));
  } catch {
    return '<p><em>Content coming soon &mdash; add a content.docx file to this blog&rsquo;s content folder.</em></p>';
  }
}

// Chart data keyed by id; a paragraph reading [chart:<id>] in the docx
// marks where each one goes.
export async function loadBlogCharts(
  slug: string,
): Promise<Record<string, BlogChartSpec>> {
  try {
    const json = await fs.readFile(
      path.join(CONTENT_DIR, slug, 'charts.json'),
      'utf8',
    );
    return JSON.parse(json);
  } catch (err) {
    // A missing file just means no charts; a JSON typo should fail the build
    if ((err as NodeJS.ErrnoException).code === 'ENOENT') return {};
    throw err;
  }
}

// Splits the HTML into [html, chartId, html, chartId, html, ...]
export const splitOnCharts = (html: string) =>
  html.split(/<p>\s*\[chart:\s*([\w-]+)\s*\]\s*<\/p>/);
