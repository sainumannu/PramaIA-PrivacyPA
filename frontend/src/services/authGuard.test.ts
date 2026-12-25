import { describe, expect, it } from '@jest/globals';
import { takeTokenFromUrl } from './authGuard';

// Specifica: PramaIA-Portal/TOKEN_NEL_FRAMMENTO.md
describe('takeTokenFromUrl', () => {
  it('legge il token dal frammento e conserva il resto', () => {
    expect(takeTokenFromUrl('?tab=2', '#c=42&token=abc.def')).toEqual({ token: 'abc.def', url: '?tab=2#c=42' });
  });

  it('accetta ancora il token nella query', () => {
    expect(takeTokenFromUrl('?token=abc&tab=2', '')).toEqual({ token: 'abc', url: '?tab=2' });
  });

  it('preferisce il frammento e toglie il token da entrambi', () => {
    expect(takeTokenFromUrl('?token=vecchio', '#token=nuovo')).toEqual({ token: 'nuovo', url: '' });
  });

  it('senza token lascia l\'indirizzo com\'è', () => {
    expect(takeTokenFromUrl('?tab=2', '#sezione')).toEqual({ token: null, url: '?tab=2#sezione' });
  });
});
