import { Box, Group, SimpleGrid, Text, ThemeIcon, Title } from '@mantine/core';
import type { Icon } from '@tabler/icons-react';
import { COLORS } from '@/app/theme';
import { DataRow } from '@/types/cachedCharts';
import CountyRankStrip, { CountyValue } from './CountyRankStrip';
import {
  COMPARISON_COLOR,
  STATE_COLOR,
  IndicatorEstimate,
  IndicatorRow,
  PRIMARY_COLOR,
  formatValue,
} from './IndicatorTable';

// Presentational: a few chosen measures at a glance, both places side by
// side with each county's rank; the All Indicators table below says whether
// each gap is significant. Neutral colors, like the table: for some measures
// (routine checkups) higher is better, for others (smoking) it's worse.

interface KeyIndicatorTilesProps {
  rows: IndicatorRow[];
  /** Measures to show, in order; missing ones are skipped. */
  measures: string[];
  /** An icon per measure, shown in the tile's corner. */
  icons?: Record<string, Icon>;
  primaryName: string;
  comparisonName: string;
  /** Set when rows carry a Vermont estimate to show as a benchmark. */
  stateName?: string;
  /** Every county's value per measure (County, Measure, Value), for ranking. */
  countyValues?: DataRow[];
  /** The county to rank, or none (e.g. for Vermont as a whole). */
  rankCounty?: string | null;
  /** The comparison's county, marked alongside it if it's a different one. */
  comparisonCounty?: string | null;
}

function valuesFor(rows: DataRow[], measure: string): CountyValue[] {
  return rows
    .filter((r) => r.Measure === measure && r.Value != null)
    .map((r) => ({ county: String(r.County), value: Number(r.Value) }));
}

export default function KeyIndicatorTiles({
  rows,
  measures,
  icons = {},
  primaryName,
  comparisonName,
  stateName,
  countyValues = [],
  rankCounty,
  comparisonCounty,
}: KeyIndicatorTilesProps) {
  const tiles = measures
    .map((m) => rows.find((r) => r.measure === m))
    .filter((r): r is IndicatorRow => r != null);
  if (tiles.length === 0) return null;

  return (
    <SimpleGrid cols={{ base: 1, xs: 2, md: 4 }} spacing="lg">
      {tiles.map((row) => (
        <Tile
          key={row.measure}
          row={row}
          icon={icons[row.measure]}
          primaryName={primaryName}
          comparisonName={comparisonName}
          stateName={stateName}
          countyValues={rankCounty ? valuesFor(countyValues, row.measure) : []}
          rankCounty={rankCounty}
          comparisonCounty={comparisonCounty}
        />
      ))}
    </SimpleGrid>
  );
}

function Tile({
  row,
  icon: TileIcon,
  primaryName,
  comparisonName,
  stateName,
  countyValues,
  rankCounty,
  comparisonCounty,
}: {
  row: IndicatorRow;
  icon?: Icon;
  primaryName: string;
  comparisonName: string;
  stateName?: string;
  countyValues: CountyValue[];
  rankCounty?: string | null;
  comparisonCounty?: string | null;
}) {
  const { primary: p, comparison: c } = row;
  const places = [
    { name: primaryName, estimate: p, color: PRIMARY_COLOR },
    { name: comparisonName, estimate: c, color: COMPARISON_COLOR },
  ];

  return (
    <Box
      pt="md"
      style={{
        height: '100%',
        display: 'flex',
        flexDirection: 'column',
        borderTop: `2px solid ${COLORS.line}`,
      }}
    >
      <Group justify="space-between" align="center" wrap="nowrap" mb="lg">
        <Text size="xs" fw={700} tt="uppercase" c={COLORS.slate} lineClamp={2}>
          {row.label}
        </Text>
        {TileIcon && (
          <ThemeIcon
            size={32}
            radius="xl"
            variant="light"
            color="gray"
            style={{ flexShrink: 0 }}
          >
            <TileIcon size={18} stroke={1.75} />
          </ThemeIcon>
        )}
      </Group>

      {/* Both places the same way, filled row by row so the names, values
          and margins line up even when one name wraps. For a town, the name
          is its county, whose estimate this is. */}
      <SimpleGrid cols={2} spacing="sm" verticalSpacing={2}>
        {places.map((place) => (
          <PlaceName key={place.color} color={place.color}>
            {place.name}
          </PlaceName>
        ))}
        {places.map((place) => (
          <Title key={place.color} order={3}>
            {formatValue(place.estimate.value, row.unit)}
          </Title>
        ))}
        {places.map((place) => (
          <Text key={place.color} size="xs" c="dimmed">
            {margin(place.estimate)}
          </Text>
        ))}
      </SimpleGrid>

      {/* Vermont as a smaller benchmark line: a third column wouldn't fit
          a quarter-width tile. */}
      {stateName && row.state?.value != null && (
        <Group gap={6} mt="sm" wrap="nowrap">
          <PlaceName color={STATE_COLOR}>{stateName}</PlaceName>
          <Text size="sm" fw={700}>
            {formatValue(row.state.value, row.unit)}
          </Text>
        </Group>
      )}

      {rankCounty && countyValues.length > 1 && (
        <Box mt="auto" pt="xl">
          <CountyRankStrip
            values={countyValues}
            county={rankCounty}
            comparisonCounty={comparisonCounty}
            stateValue={stateName ? row.state?.value : null}
            unit={row.unit}
          />
        </Box>
      )}
    </Box>
  );
}

/** "±3.5": half the 95% interval's width, blank without one. */
function margin(e: IndicatorEstimate) {
  return e.low != null && e.high != null
    ? `±${((e.high - e.low) / 2).toFixed(1)}`
    : '\u00a0';
}

/** A place name led by its color's dot, matching the rank strip and charts.
 *  Drops the ", Vermont" every name ends with, so it fits a narrow tile. */
function PlaceName({ color, children }: { color: string; children: string }) {
  return (
    <Group gap={6} wrap="nowrap" align="flex-start" style={{ minWidth: 0 }}>
      <Box
        w={8}
        h={8}
        mt={5}
        bg={color}
        style={{ borderRadius: '50%', flexShrink: 0 }}
      />
      <Text size="xs" c={COLORS.slate} lineClamp={2}>
        {children.replace(/, Vermont$/, '')}
      </Text>
    </Group>
  );
}
