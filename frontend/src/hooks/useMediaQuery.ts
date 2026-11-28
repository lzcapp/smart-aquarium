/** 响应式断点判断：1280 / 768 三档。 */
import { useEffect, useState } from 'react';

export interface BreakpointState {
  isDesktop: boolean;
  isTablet: boolean;
  isMobile: boolean;
}

function read(): BreakpointState {
  if (typeof window === 'undefined') {
    return { isDesktop: true, isTablet: false, isMobile: false };
  }
  const width = window.innerWidth;
  return {
    isDesktop: width >= 1280,
    isTablet: width >= 768 && width < 1280,
    isMobile: width < 768,
  };
}

export function useMediaQuery(): BreakpointState {
  const [state, setState] = useState<BreakpointState>(read);

  useEffect(() => {
    const handle = () => setState(read());
    window.addEventListener('resize', handle);
    return () => window.removeEventListener('resize', handle);
  }, []);

  return state;
}

export default useMediaQuery;
