'use client';

import { Grid, Group, Stack, Text } from '@mantine/core';
import { PieChart, Pie, ResponsiveContainer, Tooltip } from 'recharts';
import { DataRow } from '@/types/cachedCharts';
import {
  COMPARISON_COLOR,
  ChartBlock,
  getValue,
  useReport,
} from '@/components/Reports/shared';

function SexDonut({
  title,
  rows,
  accent,
  exporting,
}: {
  title: string;
  rows: DataRow[];
  accent: string;
  exporting: boolean;
}) {
  const data = [
    {
      name: 'Female',
      value: getValue(rows, 'Female', 'Percent') ?? 0,
      fill: accent,
    },
    {
      name: 'Male',
      value: getValue(rows, 'Male', 'Percent') ?? 0,
      fill: COMPARISON_COLOR,
    },
  ];
  return (
    <Stack align="center" gap="xs">
      {/* Two lines for every title, so the donuts line up when one wraps. */}
      <Text fw={600} ta="center" mih={50} lineClamp={2}>
        {title.replace(/, Vermont$/, '')}
      </Text>
      <ResponsiveContainer width="100%" height={220}>
        <PieChart responsive>
          <Pie
            isAnimationActive={!exporting}
            data={data}
            dataKey="value"
            nameKey="name"
            innerRadius="80%"
            outerRadius="100%"
            paddingAngle={2}
          />
          <Tooltip formatter={(value) => `${Number(value).toFixed(1)}%`} />
        </PieChart>
      </ResponsiveContainer>

      <Stack gap={2}>
        {data.map((item) => (
          <Group key={item.name} justify="space-between" w={140}>
            <Text size="sm">{item.name}</Text>
            <Text fw={700}>{item.value.toFixed(1)}%</Text>
          </Group>
        ))}
      </Stack>
    </Stack>
  );
}

export default function SexDistributionChart() {
  const { primary, comparison, state, accent, exporting } = useReport();
  const places = [primary, comparison, ...(state ? [state] : [])];
  return (
    <ChartBlock title="Sex Distribution">
      <Grid justify="space-around" align="flex-start">
        {/* Keyed by position: the two places can share a name. */}
        {places.map((place, i) => (
          <Grid.Col key={i} span={12 / places.length}>
            <SexDonut
              title={place.name}
              rows={place.current}
              accent={accent}
              exporting={exporting}
            />
          </Grid.Col>
        ))}
      </Grid>
    </ChartBlock>
  );
}
