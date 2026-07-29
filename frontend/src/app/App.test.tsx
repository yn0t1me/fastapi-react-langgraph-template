import { render, screen } from '@testing-library/react';
import { App } from './App';

describe('App', () => {
  it('renders the template foundation placeholder', () => {
    render(<App />);

    expect(
      screen.getByRole('heading', { name: 'FastAPI + React + LangGraph' }),
    ).toBeInTheDocument();
  });
});
