/** 指标定义编辑器：分组 Tab 动态生成，支持新增 CUSTOM_* 指标与自定义分组。 */
import { useState, type FormEvent } from 'react';
import { Button, Chip, Tab, Tabs, TextField } from '@mui/material';
import AddIcon from '@mui/icons-material/Add';
import { useApi } from '@/hooks/useApi';
import { useMediaQuery } from '@/hooks/useMediaQuery';
import { useAppStore } from '@/store/useAppStore';
import { useMetricStore } from '@/store/useMetricStore';
import metricDefinitionsApi from '@/api/metricDefinitions';
import type { MetricDefinition } from '@/types/metric';

export default function MetricDefinitionEditor() {
  const { isMobile } = useMediaQuery();
  const pushToast = useAppStore((state) => state.pushToast);
  const loadDictionary = useMetricStore((state) => state.loadDictionary);
  const definitions = useApi(() => metricDefinitionsApi.list(), []);
  const [activeGroup, setActiveGroup] = useState<string>('');

  const [adding, setAdding] = useState(false);
  const [key, setKey] = useState('');
  const [label, setLabel] = useState('');
  const [unit, setUnit] = useState('');
  const [group, setGroup] = useState('');

  const groups = definitions.data?.groups ?? [];
  const currentGroup = activeGroup || groups[0]?.key || '';
  const currentDefs = (definitions.data?.items ?? []).filter((item) => item.group === currentGroup);

  const reload = async () => {
    await definitions.refetch();
    await loadDictionary();
  };

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    try {
      await metricDefinitionsApi.create({
        key: key.trim().toUpperCase(),
        label: label.trim(),
        unit: unit.trim(),
        group: group || currentGroup,
        valueType: 'NUMBER',
      });
      pushToast('指标定义已新增', 'success');
      setAdding(false);
      setKey('');
      setLabel('');
      setUnit('');
      await reload();
    } catch (reason) {
      pushToast(reason instanceof Error ? reason.message : '新增失败', 'error');
    }
  };

  const remove = async (item: MetricDefinition) => {
    try {
      await metricDefinitionsApi.remove(item.key);
      pushToast('定义已删除', 'success');
      await reload();
    } catch (reason) {
      pushToast(reason instanceof Error ? reason.message : '删除失败（系统定义不可删）', 'error');
    }
  };

  return (
    <div>
      <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 14 }}>
        <span style={{ color: 'var(--text-2)', fontSize: 13, flex: 1 }}>指标字典驱动渲染，新增的 CUSTOM_* 指标立即可用于绑定。</span>
        <Button
          size="small"
          startIcon={<AddIcon />}
          onClick={() => {
            setAdding((value) => !value);
            setGroup(currentGroup);
          }}
          sx={{ minHeight: 44, color: 'var(--accent)' }}
        >
          新增指标
        </Button>
      </div>

      {adding && (
        <form
          onSubmit={(event) => void submit(event)}
          style={{ display: 'flex', gap: 10, flexWrap: 'wrap', padding: 14, marginBottom: 14, border: '1px solid var(--line)', borderRadius: 'var(--radius)' }}
        >
          <TextField label="Key（CUSTOM_ 开头）" value={key} onChange={(event) => setKey(event.target.value)} required size="small" inputProps={{ style: { fontSize: 16 } }} />
          <TextField label="名称" value={label} onChange={(event) => setLabel(event.target.value)} required size="small" inputProps={{ style: { fontSize: 16 } }} />
          <TextField label="单位" value={unit} onChange={(event) => setUnit(event.target.value)} size="small" inputProps={{ style: { fontSize: 16 } }} />
          <TextField label="分组 Key" value={group} onChange={(event) => setGroup(event.target.value)} size="small" inputProps={{ style: { fontSize: 16 } }} />
          <Button type="submit" variant="contained" sx={{ minHeight: 44, background: "var(--accent)", color: "#1a150d" }}>保存</Button>
        </form>
      )}

      <Tabs
        value={currentGroup}
        onChange={(_, value: string) => setActiveGroup(value)}
        variant={isMobile ? 'scrollable' : 'standard'}
        scrollButtons="auto"
        textColor="inherit"
        TabIndicatorProps={{ style: { background: 'var(--accent)' } }}
        sx={{ mb: 2, minHeight: 44 }}
      >
        {groups.map((item) => (
          <Tab key={item.key} value={item.key} label={item.label} sx={{ minHeight: 44, color: currentGroup === item.key ? 'var(--accent)' : 'var(--text-3)', fontSize: 12 }} />
        ))}
      </Tabs>

      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
        {currentDefs.map((item) => (
          <div
            key={item.key}
            style={{ display: 'flex', alignItems: 'center', gap: 8, padding: '8px 12px', border: '1px solid var(--line)', borderRadius: 'var(--radius)', minHeight: 44 }}
          >
            <span style={{ fontSize: 13, color: 'var(--text)' }}>{item.label}</span>
            <Chip size="small" label={item.key} sx={{ fontSize: 10, color: 'var(--text-3)' }} />
            {item.isSystem === false && (
              <Button size="small" onClick={() => void remove(item)} sx={{ minWidth: 44, minHeight: 44, color: "var(--danger)", fontSize: 11 }}>删除</Button>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
