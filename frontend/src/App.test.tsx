import { describe, expect, it } from 'vitest';
import { render, screen } from '@testing-library/react';
import { App } from './App';

describe('PREVENTIQ AI Frontend', () => {
  it('renders public landing page hero and tagline cleanly', () => {
    render(<App />);
    expect(screen.getByText(/Predict Failure/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Explore the Platform/i })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: /Six Intelligence Engines/i })).toBeInTheDocument();
    expect(screen.getByText(/DEMONSTRATION PREVIEW/i)).toBeInTheDocument();
  });
});
