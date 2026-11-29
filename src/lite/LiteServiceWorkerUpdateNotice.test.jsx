// @vitest-environment jsdom
import '@testing-library/jest-dom/vitest';
import React from 'react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { afterEach, describe, expect, it } from 'vitest';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import LiteServiceWorkerUpdateNotice from './LiteServiceWorkerUpdateNotice.jsx';
import {
  announceLiteServiceWorkerUpdate,
  resetLiteServiceWorkerRuntimeForTests,
} from '../lib/liteServiceWorkerRuntime.js';

afterEach(() => {
  cleanup();
  resetLiteServiceWorkerRuntimeForTests();
});

function renderNotice() {
  const queryClient = new QueryClient();
  return render(
    <QueryClientProvider client={queryClient}>
      <LiteServiceWorkerUpdateNotice />
    </QueryClientProvider>,
  );
}

describe('Lite service-worker update notice', () => {
  it('lets an operator dismiss the notice without applying the update', async () => {
    const apply = async () => true;
    announceLiteServiceWorkerUpdate(apply);
    renderNotice();

    expect(screen.getByText('App update ready')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Dismiss app update notice' }));

    expect(screen.queryByText('App update ready')).not.toBeInTheDocument();
  });

  it('shows a newly announced update after a prior notice was dismissed', async () => {
    announceLiteServiceWorkerUpdate(async () => true);
    renderNotice();
    fireEvent.click(screen.getByRole('button', { name: 'Dismiss app update notice' }));

    announceLiteServiceWorkerUpdate(async () => true);

    await waitFor(() => expect(screen.getByText('App update ready')).toBeInTheDocument());
  });
});
