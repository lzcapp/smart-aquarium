/** 开关工具栏：新增、从设备导入、批量全开/全关、刷新。 */
import { Button } from '@mui/material';
import AddIcon from '@mui/icons-material/Add';
import RefreshIcon from '@mui/icons-material/Refresh';
import FileDownloadIcon from '@mui/icons-material/FileDownload';

interface SwitchToolbarProps {
  hasItems: boolean;
  busy: boolean;
  onAdd: () => void;
  onImport: () => void;
  onBatch: (command: 'ON' | 'OFF') => void;
  onRefresh: () => void;
}

export default function SwitchToolbar({
  hasItems,
  busy,
  onAdd,
  onImport,
  onBatch,
  onRefresh,
}: SwitchToolbarProps) {
  return (
    <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
      <Button
        variant="contained"
        startIcon={<AddIcon />}
        disabled={busy}
        onClick={onAdd}
        sx={{ minHeight: 44, background: 'var(--accent)', color: '#1a150d' }}
      >
        新增开关
      </Button>
      <Button
        variant="outlined"
        startIcon={<FileDownloadIcon />}
        disabled={busy}
        onClick={onImport}
        sx={{ minHeight: 44, color: 'var(--text-2)', borderColor: 'var(--line)' }}
      >
        导入设备
      </Button>
      <Button
        variant="outlined"
        disabled={busy || !hasItems}
        onClick={() => onBatch('ON')}
        sx={{ minHeight: 44, color: 'var(--text-2)', borderColor: 'var(--line)' }}
      >
        全部开启
      </Button>
      <Button
        variant="outlined"
        disabled={busy || !hasItems}
        onClick={() => onBatch('OFF')}
        sx={{ minHeight: 44, color: 'var(--text-2)', borderColor: 'var(--line)' }}
      >
        全部关闭
      </Button>
      <Button
        variant="text"
        startIcon={<RefreshIcon />}
        disabled={busy}
        onClick={onRefresh}
        sx={{ minHeight: 44, color: 'var(--text-3)' }}
      >
        刷新
      </Button>
    </div>
  );
}
