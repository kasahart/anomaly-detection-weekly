import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import TrendSummary from '../components/TrendSummary'

describe('TrendSummary', () => {
  it('renders all trend lines', () => {
    const trend = ['外観検査でゼロショット手法が進んだ', '時系列異常検知の評価が見直された', '異音検知が注目を集めた']
    render(<TrendSummary trend={trend} />)
    expect(screen.getByText(/外観検査でゼロショット手法が進んだ/)).toBeInTheDocument()
    expect(screen.getByText(/時系列異常検知の評価が見直された/)).toBeInTheDocument()
    expect(screen.getByText(/異音検知が注目を集めた/)).toBeInTheDocument()
  })

  it('strips circled number prefixes from trend lines', () => {
    const trend = ['① 外観検査の研究', '② 映像異常検知の進展']
    render(<TrendSummary trend={trend} />)
    expect(screen.getByText(/外観検査の研究/)).toBeInTheDocument()
    expect(screen.queryByText(/①/)).not.toBeInTheDocument()
  })

  it('renders number prefixes 1. 2. 3.', () => {
    const trend = ['A', 'B', 'C']
    render(<TrendSummary trend={trend} />)
    expect(screen.getByText('1.')).toBeInTheDocument()
    expect(screen.getByText('2.')).toBeInTheDocument()
    expect(screen.getByText('3.')).toBeInTheDocument()
  })

  it('renders empty trend gracefully', () => {
    const { container } = render(<TrendSummary trend={[]} />)
    expect(container.querySelectorAll('div > div').length).toBeGreaterThan(0)
  })

  it('renders section header', () => {
    render(<TrendSummary trend={[]} />)
    expect(screen.getByText(/今週の技術トレンド/)).toBeInTheDocument()
  })
})
