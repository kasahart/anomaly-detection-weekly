import { describe, it, expect, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import CategoryFilter from '../components/CategoryFilter'

const CATS = [
  { id: 'acoustic', label: '音・振動', color: '#38bdf8', papers: [] },
  { id: 'image',    label: '画像・外観検査', color: '#4ade80', papers: [] },
  { id: 'timeseries', label: '時系列・センサ', color: '#fb923c', papers: [] },
]

describe('CategoryFilter', () => {
  it('renders すべて button', () => {
    render(<CategoryFilter categories={CATS} active="all" onChange={() => {}} />)
    expect(screen.getByText('すべて')).toBeInTheDocument()
  })

  it('renders all category buttons', () => {
    render(<CategoryFilter categories={CATS} active="all" onChange={() => {}} />)
    expect(screen.getByText('音・振動')).toBeInTheDocument()
    expect(screen.getByText('画像・外観検査')).toBeInTheDocument()
    expect(screen.getByText('時系列・センサ')).toBeInTheDocument()
  })

  it('calls onChange with correct id when clicked', () => {
    const onChange = vi.fn()
    render(<CategoryFilter categories={CATS} active="all" onChange={onChange} />)
    fireEvent.click(screen.getByText('画像・外観検査'))
    expect(onChange).toHaveBeenCalledWith('image')
  })

  it('calls onChange with all when すべて clicked', () => {
    const onChange = vi.fn()
    render(<CategoryFilter categories={CATS} active="acoustic" onChange={onChange} />)
    fireEvent.click(screen.getByText('すべて'))
    expect(onChange).toHaveBeenCalledWith('all')
  })

  it('renders nothing for empty categories', () => {
    const { container } = render(<CategoryFilter categories={[]} active="all" onChange={() => {}} />)
    expect(container.querySelectorAll('button')).toHaveLength(1) // Only the "All" button.
  })
})
