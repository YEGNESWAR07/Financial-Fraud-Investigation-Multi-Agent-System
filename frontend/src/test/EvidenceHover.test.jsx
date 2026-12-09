import React from 'react';
import { expect, test } from 'vitest';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import EvidenceHover from '../components/EvidenceHover.jsx';

test('keyboard focus opens the disclosure and Escape closes it with focus restored', async () => {
  const user = userEvent.setup();
  render(
    <>
      <button type="button">Before</button>
      <EvidenceHover label="E1" fullText="Full passage for E1">E1</EvidenceHover>
      <button type="button">After</button>
    </>,
  );

  const trigger = screen.getByRole('button', { name: /show evidence details for e1/i });
  expect(trigger).toHaveAttribute('aria-haspopup', 'dialog');
  expect(screen.queryByText('Full passage for E1')).not.toBeInTheDocument();

  await user.tab();
  expect(screen.getByRole('button', { name: 'Before' })).toHaveFocus();
  await user.tab();
  expect(trigger).toHaveFocus();

  expect(await screen.findByRole('dialog')).toHaveTextContent('Full passage for E1');
  await user.keyboard('{Escape}');
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
  expect(trigger).toHaveFocus();
});

test('hovering opens the disclosure without a modal backdrop and unhovering closes it', async () => {
  const user = userEvent.setup();
  render(
    <EvidenceHover label="E2" fullText="Full passage for E2">E2</EvidenceHover>,
  );

  const trigger = screen.getByRole('button', { name: /show evidence details for e2/i });
  await user.hover(trigger);

  const dialog = await screen.findByRole('dialog');
  expect(dialog).toHaveTextContent('Full passage for E2');
  expect(document.body.style.overflow).not.toBe('hidden');
  expect(document.querySelector('.MuiBackdrop-root')).toBeNull();

  await user.unhover(trigger);
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
});
