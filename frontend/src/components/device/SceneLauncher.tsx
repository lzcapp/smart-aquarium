import { useState } from 'react';
import { Button } from '@mui/material';
import { devicesApi } from '@/api/devices';

interface SceneLauncherProps {
  sceneIds: string[];
  simulation: boolean;
}

const SCENE_LABEL: Record<string, string> = {
  winter_keep_warm: '冬季恒温',
  summer_cooling: '夏季散热',
};

/** 米家场景快捷触发入口。 */
export default function SceneLauncher({ sceneIds, simulation }: SceneLauncherProps) {
  const [running, setRunning] = useState<string | null>(null);

  const run = async (sceneId: string) => {
    setRunning(sceneId);
    try {
      await devicesApi.runScene(sceneId);
    } finally {
      setRunning(null);
    }
  };

  if (!sceneIds.length) {
    return <div style={{ fontSize: 12, color: 'var(--text-3)' }}>尚未配置场景 ID</div>;
  }

  return (
    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 10 }}>
      {sceneIds.map((sceneId) => (
        <Button
          key={sceneId}
          size="small"
          variant="outlined"
          disabled={running === sceneId}
          onClick={() => void run(sceneId)}
        >
          {running === sceneId ? '执行中…' : SCENE_LABEL[sceneId] ?? sceneId}
        </Button>
      ))}
      {simulation && (
        <span style={{ fontSize: 10, color: 'var(--accent)', alignSelf: 'center' }}>
          演示模式下仅模拟执行
        </span>
      )}
    </div>
  );
}
