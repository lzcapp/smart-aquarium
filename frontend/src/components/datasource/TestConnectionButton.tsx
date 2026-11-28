import { useState } from 'react';
import { Button } from '@mui/material';
import { datasourceApi } from '@/api/datasource';
import type { SourceKind, TestResult } from '@/types/datasource';

interface TestConnectionButtonProps {
  kind: SourceKind;
}

/** 测试连接按钮与脱敏结果展示。 */
export default function TestConnectionButton({ kind }: TestConnectionButtonProps) {
  const [testing, setTesting] = useState(false);
  const [result, setResult] = useState<TestResult | null>(null);

  const test = async () => {
    setTesting(true);
    setResult(null);
    try {
      const value = await datasourceApi.test(kind);
      setResult(value);
    } finally {
      setTesting(false);
    }
  };

  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
      <Button size="small" variant="outlined" disabled={testing} onClick={() => void test()}>
        {testing ? '测试中…' : '测试连接'}
      </Button>
      {result && (
        <span style={{ fontSize: 11, color: result.ok ? 'var(--ok)' : 'var(--danger)' }}>
          {result.ok ? '连接正常' : '连接失败'} · {result.detail} · {result.latencyMs}ms
        </span>
      )}
    </div>
  );
}
