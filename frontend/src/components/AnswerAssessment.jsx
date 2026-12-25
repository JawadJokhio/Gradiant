import { useCallback, useEffect, useMemo, useState } from 'react'
import { ArrowLeft, CheckCircle2, ClipboardCheck, Loader2, Upload } from 'lucide-react'
import { sessionId } from './SessionTracker'

const BASE_URL = 'http://localhost:8000'
const MAX_IMAGE_BYTES = 10 * 1024 * 1024

function ImageInput({ label, file, onChange, onExtract, extracting, mode }) {
    return (
        <div className="space-y-3 rounded-2xl border border-[var(--border-color)] bg-[var(--bg-cream)] p-4">
            <label className="block text-sm font-bold text-[var(--text-dark)]">{label}</label>
            <input
                type="file"
                accept="image/*"
                onChange={(event) => onChange(event.target.files?.[0] || null)}
                className="block w-full text-sm text-[var(--text-muted)] file:mr-3 file:rounded-xl file:border-0 file:bg-[var(--primary-purple)] file:px-4 file:py-2 file:font-bold file:text-white"
            />
            {file && (
                <div className="flex flex-wrap items-center justify-between gap-3">
                    <span className="text-xs text-[var(--text-muted)]">{file.name}</span>
                    <button
                        type="button"
                        onClick={() => onExtract(file, mode)}
                        disabled={extracting}
                        className="inline-flex items-center gap-2 rounded-xl border border-[var(--primary-purple)]/20 px-3 py-2 text-xs font-bold text-[var(--primary-purple)] disabled:opacity-50"
                    >
                        {extracting ? <Loader2 size={14} className="animate-spin" /> : <Upload size={14} />}
                        {extracting ? 'Reading…' : 'Read image with OCR'}
                    </button>
                </div>
            )}
        </div>
    )
}

export default function AnswerAssessment({ subject, onBack }) {
    const [question, setQuestion] = useState('')
    const [answer, setAnswer] = useState('')
    const [criteria, setCriteria] = useState('')
    const [topicTag, setTopicTag] = useState('')
    const [marks, setMarks] = useState(4)
    const [questionImage, setQuestionImage] = useState(null)
    const [answerImage, setAnswerImage] = useState(null)
    const [reading, setReading] = useState('')
    const [submitting, setSubmitting] = useState(false)
    const [notice, setNotice] = useState('')
    const [error, setError] = useState('')
    const [evaluation, setEvaluation] = useState(null)
    const [history, setHistory] = useState([])
    const [progress, setProgress] = useState(null)
    const [historyLoading, setHistoryLoading] = useState(true)

    const averagePercent = useMemo(() => {
        const criteriaResults = history.filter((item) => item.marking_basis === 'provided_criteria' && ['medium', 'high'].includes(item.confidence))
        const marksAwarded = criteriaResults.reduce((sum, item) => sum + item.marks_awarded, 0)
        const marksAvailable = criteriaResults.reduce((sum, item) => sum + item.marks_available, 0)
        return marksAvailable ? Math.round((marksAwarded / marksAvailable) * 100) : null
    }, [history])

    const loadHistory = useCallback(async () => {
        setHistoryLoading(true)
        try {
            const response = await fetch(`${BASE_URL}/api/assessments/history?subject=${encodeURIComponent(subject.id)}`, {
                headers: { 'X-Session-ID': sessionId },
            })
            if (!response.ok) throw new Error('Could not load assessment history.')
            const data = await response.json()
            setHistory(data.assessments || [])
            const progressResponse = await fetch(`${BASE_URL}/api/assessments/progress?subject=${encodeURIComponent(subject.id)}`, {
                headers: { 'X-Session-ID': sessionId },
            })
            if (progressResponse.ok) setProgress(await progressResponse.json())
        } catch {
            setHistory([])
            setProgress(null)
        } finally {
            setHistoryLoading(false)
        }
    }, [subject.id])

    useEffect(() => {
        loadHistory()
    }, [loadHistory])

    const handleImageChange = (setter) => (file) => {
        setError('')
        if (file && (!file.type.startsWith('image/') || file.size > MAX_IMAGE_BYTES)) {
            setError('Choose an image file smaller than 10 MB.')
            setter(null)
            return
        }
        setter(file)
    }

    const extractImageText = async (file, mode, target) => {
        setReading(target)
        setError('')
        const formData = new FormData()
        formData.append('image', file)
        formData.append('mode', mode)
        formData.append('subject', subject.id)
        formData.append('purpose', target === 'answer' ? 'answer' : 'question')
        try {
            const response = await fetch(`${BASE_URL}/api/ocr/extract`, { method: 'POST', body: formData })
            const data = await response.json().catch(() => ({}))
            if (response.status === 422) {
                const detail = data.detail || 'The image contains irrelevant content. Please use the right image.'
                throw new Error(data.reason ? `${detail} (${data.reason})` : detail)
            }
            if (!response.ok) throw new Error(data.detail || 'OCR could not read this image.')
            if (!data.raw_text?.trim()) throw new Error('This image does not contain readable text. Please use the right image with clear text.')
            if (target === 'question') setQuestion(data.raw_text)
            else setAnswer(data.raw_text)
            setNotice(`OCR finished (${Math.round((data.confidence || 0) * 100)}% average confidence). Review and correct the text before evaluation.`)
        } catch (requestError) {
            setError(requestError.message || 'OCR is unavailable. You can enter the text manually.')
        } finally {
            setReading('')
        }
    }

    const handleEvaluate = async () => {
        setError('')
        setNotice('')
        setEvaluation(null)
        if (question.trim().length < 3 || !answer.trim()) {
            setError('Enter the question and your answer before requesting evaluation.')
            return
        }
        setSubmitting(true)
        try {
            const response = await fetch(`${BASE_URL}/api/assessments/evaluate`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-Session-ID': sessionId,
                },
                body: JSON.stringify({
                    subject: subject.id,
                    question_text: question.trim(),
                    answer_text: answer.trim(),
                    marks_available: Number(marks),
                    marking_criteria: criteria.trim() || null,
                    topic_tag: topicTag.trim() || null,
                }),
            })
            const data = await response.json()
            if (!response.ok) throw new Error(data.detail || 'The answer could not be evaluated.')
            setEvaluation(data)
            setNotice('Evaluation complete. This AI-assisted result is provisional and has been saved to this browser session.')
            await loadHistory()
        } catch (requestError) {
            setError(requestError.message || 'The answer could not be evaluated.')
        } finally {
            setSubmitting(false)
        }
    }

    const handleDecline = () => {
        setNotice('No evaluation was requested. This answer was not sent for grading or saved.')
        setEvaluation(null)
        setError('')
    }

    return (
        <main className="min-h-screen bg-[var(--bg-cream)] px-4 py-8 text-[var(--text-dark)] md:px-8">
            <div className="mx-auto max-w-6xl space-y-8">
                <header className="flex flex-wrap items-center justify-between gap-4">
                    <button onClick={onBack} className="inline-flex items-center gap-2 font-bold text-[var(--primary-purple)]">
                        <ArrowLeft size={18} /> Back to {subject.name}
                    </button>
                    <span className="rounded-full bg-[var(--primary-purple)]/10 px-4 py-2 text-xs font-black uppercase tracking-wider text-[var(--primary-purple)]">
                        {subject.name} · Answer assessment
                    </span>
                </header>

                <div className="grid gap-8 lg:grid-cols-[minmax(0,1.5fr)_minmax(280px,0.8fr)]">
                    <section className="space-y-6 rounded-[2rem] border border-[var(--border-color)] bg-[var(--bg-card)] p-5 shadow-xl shadow-purple-900/5 md:p-8">
                        <div>
                            <h1 className="text-3xl font-black text-[var(--primary-purple)]">Submit your answer</h1>
                            <p className="mt-2 text-sm leading-relaxed text-[var(--text-muted)]">
                                Add the question and your response. You can type or use separate images for OCR. Review the extracted text before choosing whether to evaluate.
                            </p>
                        </div>

                        <div className="space-y-3">
                            <ImageInput label="Question image (optional)" file={questionImage} onChange={handleImageChange(setQuestionImage)} onExtract={(file, mode) => extractImageText(file, mode, 'question')} extracting={reading === 'question'} mode="printed" />
                            <label className="block space-y-2">
                                <span className="text-sm font-bold">Question text</span>
                                <textarea value={question} onChange={(event) => setQuestion(event.target.value)} rows={4} maxLength={12000} placeholder="Type the exact question, including its command word and any parts…" className="w-full rounded-2xl border border-[var(--border-color)] bg-[var(--bg-cream)] p-4 text-sm outline-none focus:ring-2 focus:ring-[var(--primary-purple)]/30" />
                            </label>
                        </div>

                        <div className="space-y-3">
                            <ImageInput label="Your answer image (optional)" file={answerImage} onChange={handleImageChange(setAnswerImage)} onExtract={(file, mode) => extractImageText(file, mode, 'answer')} extracting={reading === 'answer'} mode="handwriting" />
                            <label className="block space-y-2">
                                <span className="text-sm font-bold">Your answer</span>
                                <textarea value={answer} onChange={(event) => setAnswer(event.target.value)} rows={7} maxLength={20000} placeholder="Type your response or run OCR on your answer image, then check the transcription…" className="w-full rounded-2xl border border-[var(--border-color)] bg-[var(--bg-cream)] p-4 text-sm outline-none focus:ring-2 focus:ring-[var(--primary-purple)]/30" />
                            </label>
                        </div>

                        <label className="block space-y-2 text-sm font-bold">
                            <span>Topic / area label (optional)</span>
                            <input type="text" value={topicTag} onChange={(event) => setTopicTag(event.target.value)} maxLength={100} placeholder="Use the same wording again for related practice, e.g. supply and demand" className="w-full rounded-xl border border-[var(--border-color)] bg-[var(--bg-cream)] p-3 text-sm font-normal" />
                            <span className="block text-xs font-normal text-[var(--text-muted)]">This is a learner-entered grouping label, not a verified Cambridge syllabus topic.</span>
                        </label>

                        <div className="grid gap-4 sm:grid-cols-[160px_1fr]">
                            <label className="space-y-2 text-sm font-bold">
                                <span>Maximum marks</span>
                                <input type="number" min="1" max="100" value={marks} onChange={(event) => setMarks(event.target.value)} className="w-full rounded-xl border border-[var(--border-color)] bg-[var(--bg-cream)] p-3" />
                            </label>
                            <label className="space-y-2 text-sm font-bold">
                                <span>Mark scheme / teacher criteria (optional)</span>
                                <textarea value={criteria} onChange={(event) => setCriteria(event.target.value)} rows={3} maxLength={12000} placeholder="Paste the criteria for this exact question to ground the feedback…" className="w-full rounded-xl border border-[var(--border-color)] bg-[var(--bg-cream)] p-3 text-sm font-normal" />
                            </label>
                        </div>

                        <div className="rounded-2xl border border-amber-300/70 bg-amber-50 p-4 text-sm leading-relaxed text-amber-900 dark:bg-amber-900/10 dark:text-amber-200">
                            <strong>Important:</strong> Scores are always provisional AI-assisted practice feedback, not official Cambridge marks or grades. Without criteria for this exact question, the score is an indicative estimate. Check OCR text before evaluation.
                        </div>

                        <div className="space-y-3 border-t border-[var(--border-color)] pt-5">
                            <p className="font-bold">Would you like us to evaluate this answer and save the result?</p>
                            <div className="flex flex-wrap gap-3">
                                <button onClick={handleEvaluate} disabled={submitting || !!reading} className="inline-flex items-center gap-2 rounded-xl bg-[var(--primary-purple)] px-5 py-3 font-bold text-white disabled:cursor-not-allowed disabled:opacity-50">
                                    {submitting ? <Loader2 size={17} className="animate-spin" /> : <ClipboardCheck size={17} />}
                                    {submitting ? 'Evaluating…' : 'Yes — evaluate and save'}
                                </button>
                                <button onClick={handleDecline} disabled={submitting} className="rounded-xl border border-[var(--border-color)] px-5 py-3 font-bold text-[var(--text-dark)] disabled:opacity-50">No — do not evaluate</button>
                            </div>
                        </div>

                        {notice && <p role="status" className="rounded-xl bg-emerald-500/10 p-3 text-sm text-emerald-700 dark:text-emerald-300">{notice}</p>}
                        {error && <p role="alert" className="rounded-xl bg-rose-500/10 p-3 text-sm text-rose-700 dark:text-rose-300">{error}</p>}

                        {evaluation && (
                            <section className="space-y-5 rounded-2xl border border-emerald-500/30 bg-emerald-500/5 p-5" aria-live="polite">
                                <div className="flex flex-wrap items-center justify-between gap-3">
                                    <div className="flex items-center gap-3">
                                        <CheckCircle2 className="text-emerald-600" />
                                        <h2 className="text-xl font-black">Practice result</h2>
                                    </div>
                                    <strong className="text-2xl text-[var(--primary-purple)]">{evaluation.marks_awarded}/{evaluation.marks_available}</strong>
                                </div>
                                <p className="text-sm">{evaluation.overall_feedback}</p>
                                <p className="text-xs font-bold uppercase tracking-wide text-amber-700 dark:text-amber-300">
                                    {evaluation.marking_basis === 'provided_criteria' ? 'Based on criteria you supplied' : 'Indicative estimate — no criteria supplied'} · Confidence: {evaluation.confidence}
                                </p>
                                <div className="space-y-3">
                                    {evaluation.criteria.map((item, index) => (
                                        <article key={`${item.criterion}-${index}`} className="rounded-xl bg-[var(--bg-card)] p-4">
                                            <div className="flex justify-between gap-4 text-sm font-bold"><span>{item.criterion}</span><span>{item.marks_awarded}/{item.marks_available}</span></div>
                                            <p className="mt-2 text-sm text-[var(--text-muted)]"><strong>Evidence:</strong> {item.evidence}</p>
                                            <p className="mt-1 text-sm text-[var(--text-muted)]">{item.feedback}</p>
                                        </article>
                                    ))}
                                </div>
                                {!!evaluation.improvements?.length && <div><h3 className="font-bold">Next steps</h3><ul className="mt-2 list-disc space-y-1 pl-5 text-sm">{evaluation.improvements.map((item, index) => <li key={`${index}-${item}`}>{item}</li>)}</ul></div>}
                            </section>
                        )}
                    </section>

                    <aside className="h-fit space-y-5 rounded-[2rem] border border-[var(--border-color)] bg-[var(--bg-card)] p-6 shadow-xl shadow-purple-900/5">
                        <div>
                            <h2 className="text-xl font-black text-[var(--primary-purple)]">{subject.name} progress</h2>
                            <p className="mt-1 text-sm text-[var(--text-muted)]">Saved evaluations in this browser session only.</p>
                        </div>
                        <div className="grid grid-cols-2 gap-3">
                            <div className="rounded-2xl bg-[var(--bg-cream)] p-4"><div className="text-2xl font-black">{history.length}</div><div className="text-xs text-[var(--text-muted)]">evaluated answers</div></div>
                            <div className="rounded-2xl bg-[var(--bg-cream)] p-4"><div className="text-2xl font-black">{averagePercent === null ? '—' : `${averagePercent}%`}</div><div className="text-xs text-[var(--text-muted)]">weighted score · usable criteria results</div></div>
                        </div>
                        <div className="space-y-3 border-t border-[var(--border-color)] pt-4">
                            <div>
                                <h3 className="text-sm font-black uppercase tracking-wide">Repeated areas to practise</h3>
                                <p className="mt-1 text-xs text-[var(--text-muted)]">Only results with medium/high model confidence and the same supplied criteria are grouped. Confidence is not independently calibrated; three attempts is a conservative pilot threshold, not an official grade rule.</p>
                            </div>
                            {!progress ? <p className="text-sm text-[var(--text-muted)]">Progress data is not available yet.</p> : progress.practice_priorities.length === 0 ? <p className="text-sm text-[var(--text-muted)]">No repeated practice priority identified yet. Keep using the same criteria and topic label where they apply.</p> : progress.practice_priorities.slice(0, 5).map((item, index) => (
                                <article key={`${item.criterion}-${item.topic_tag || ''}-${index}`} className="rounded-xl border border-amber-400/40 bg-amber-500/5 p-3">
                                    <div className="flex justify-between gap-3 text-sm font-bold"><span>{item.criterion}</span><span>{item.attainment_percent}%</span></div>
                                    {item.topic_tag && <p className="mt-1 text-xs text-[var(--text-muted)]">Topic tag: {item.topic_tag}</p>}
                                    <p className="mt-1 text-xs text-[var(--text-muted)]">{item.attempts} attempts · {item.marks_awarded}/{item.marks_available} marks across matching criteria</p>
                                    {item.latest_feedback && <p className="mt-2 text-xs leading-relaxed"><strong>Recent next step:</strong> {item.latest_feedback}</p>}
                                    {item.trend_change_percentage_points !== null && <p className="mt-1 text-xs font-bold">Recent change: {item.trend_change_percentage_points > 0 ? '+' : ''}{item.trend_change_percentage_points} percentage points</p>}
                                </article>
                            ))}
                            {progress?.skill_progress?.some((item) => item.status === 'insufficient_evidence') && (
                                <p className="rounded-xl bg-[var(--bg-cream)] p-3 text-xs text-[var(--text-muted)]">Some criteria have fewer than three matching attempts, so there is not enough evidence to identify a recurring area yet.</p>
                            )}
                        </div>
                        <div className="space-y-3">
                            <h3 className="text-sm font-black uppercase tracking-wide">Recent attempts</h3>
                            {historyLoading ? <p className="text-sm text-[var(--text-muted)]">Loading…</p> : history.length === 0 ? <p className="text-sm text-[var(--text-muted)]">No evaluated answers saved yet.</p> : history.slice().reverse().slice(0, 8).map((item) => (
                                <details key={item.assessment_id} className="rounded-xl border border-[var(--border-color)] p-3">
                                    <summary className="flex cursor-pointer list-none justify-between gap-3 text-sm font-bold"><span className="line-clamp-2">{item.question_text}</span><span className="shrink-0 text-[var(--primary-purple)]">{item.marks_awarded}/{item.marks_available}</span></summary>
                                    <p className="mt-3 whitespace-pre-wrap text-xs text-[var(--text-muted)]">{item.overall_feedback}</p>
                                    <p className="mt-2 text-[10px] uppercase tracking-wide text-amber-700 dark:text-amber-300">Provisional · {new Date(item.created_at).toLocaleDateString()}</p>
                                </details>
                            ))}
                        </div>
                    </aside>
                </div>
            </div>
        </main>
    )
}