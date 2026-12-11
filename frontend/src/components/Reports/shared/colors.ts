// Neutral series for the benchmark place on every chart; the primary place
// takes its topic's accent so a topic reads as one color at a glance.
export const COMPARISON_COLOR = '#868e96';
// Vermont benchmark: a Green Mountain green, dashed on lines. No topic accent
// is green, so the three series never share a hue.
export const STATE_COLOR = '#1E7B4A';

export const TOPIC_ACCENTS: Record<string, string> = {
  Demographics: '#2F4F6F',
  Housing: '#A4452C',
  'Labor & Economy': '#4A6FA5',
  'Land Use': '#8B7A3A',
  'Community Health': '#6B3F5E',
};

export const DEFAULT_ACCENT = '#2F4F6F';
