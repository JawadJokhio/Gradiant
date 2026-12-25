import { useEffect, useState } from 'react'
import { FileText, Loader2, CheckCircle2, AlertCircle, Edit3, ShieldAlert } from 'lucide-react'

const BASE_URL = 'http://localhost:8000'

/**
 * OCRViewer - Displays extracted text from an uploaded image.
 * Enforces text-presence and CAIE O-Level subject relevance via /api/ocr/extract.
 *
 * Props:
 *   imageFile          {File}     - The File object from an <input type="file">
 *   mode               {string}   - "auto" | "printed" | "handwriting" | "math"
 *   subject            {string}   - Optional CAIE O-Level subject key ("history" | "geography" | ...)
 *   purpose            {string}   - "question" | "answer"
 *   onTextExtracted    {Function} - Callback receiving the final extracted text string
 *   onValidationChange {Function} - Callback receiving { status: 'idle' | 'valid' | 'invalid' | 'error', code?, message?, reason? }
 */
export default function OCRViewer({
    imageFile,
    mode = 'auto',
    subject,
    purpose = 'question',
    onTextExtracted,
    onValidationChange,
}) {
    const [ocrText, setOcrText] = useState('')
    const [loading, setLoading] = useState(false)
    const [confidence, setConfidence] = useState(null)
    const [language, setLanguage] = useState(null)
    const [error, setError] = useState(null)
    const [errorKind, setErrorKind] = useState('warning') // 'warning' | 'rejected'
    const [rejectionReason, setRejectionReason] = useState('')
    const [edited, setEdited] = useState(false)

    // Reset OCR state whenever the student picks a new image
    useEffect(() => {
        setOcrText('')
        setConfidence(null)
        setLanguage(null)
        setError(null)
        setErrorKind('warning')
        setRejectionReason('')
        setEdited(false)
        onValidationChange?.({ status: 'idle' })
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [imageFile])

    const runOCR = async () => {
        if (!imageFile) return
        setLoading(true)
        setError(null)
        setErrorKind('warning')
        setRejectionReason('')
        setEdited(false)

        const formData = new FormData()
        formData.append('image', imageFile)
        formData.append('mode', mode)
        if (subject) formData.append('subject', subject)
        formData.append('purpose', purpose)

        try {
            const res = await fetch(`${BASE_URL}/api/ocr/extract`, {
                method: 'POST',
                body: formData,
            })

            if (res.status === 422) {
                const body = await res.json().catch(() => ({}))
                const message = body.detail || 'The image contains irrelevant content. Please use the right image.'
                const reason = body.reason || ''
                const code = body.code || 'IRRELEVANT_CONTENT'
                setOcrText('')
                setConfidence(null)
                setLanguage(null)
                setErrorKind('rejected')
                setError(message)
                setRejectionReason(reason)
                onTextExtracted?.('')
                onValidationChange?.({ status: 'invalid', code, message, reason })
                return
            }

            if (!res.ok) {
                const detail = await res.json().then(d => d.detail || '').catch(() => '')
                setErrorKind('warning')
                setError(`OCR unavailable (${res.status}${detail ? ': ' + detail : ''}). The AI vision model will analyse the image directly.`)
                onTextExtracted?.('')
                onValidationChange?.({ status: 'error' })
                return
            }

            const data = await res.json()

            if (!data.raw_text || data.raw_text.trim() === '') {
                const message = 'This image does not contain readable text. Please use the right image with clear text.'
                setOcrText('')
                setConfidence(null)
                setLanguage(null)
                setErrorKind('rejected')
                setError(message)
                setRejectionReason('')
                onTextExtracted?.('')
                onValidationChange?.({ status: 'invalid', code: 'NO_TEXT', message })
                return
            }

            setOcrText(data.raw_text)
            setConfidence(data.confidence)
            setLanguage(data.language_detected)
            onTextExtracted?.(data.raw_text)
            onValidationChange?.({ status: 'valid' })
        } catch (err) {
            const isNetworkErr = err instanceof TypeError && err.message.includes('fetch')
            setErrorKind('warning')
            setError(
                isNetworkErr
                    ? 'Cannot reach the backend server. Make sure it is running (python main.py in the backend folder). The AI vision model will be used directly.'
                    : 'OCR extraction failed. The AI vision model will analyse the image directly.'
            )
            onTextExtracted?.('')
            onValidationChange?.({ status: 'error' })
        } finally {
            setLoading(false)
        }
    }

    const handleTextChange = (e) => {
        setOcrText(e.target.value)
        setEdited(true)
        onTextExtracted?.(e.target.value)
    }

    const confidenceColor =
        confidence === null ? ''
        : confidence > 0.75 ? 'text-emerald-500'
        : confidence > 0.45 ? 'text-amber-500'
        : 'text-rose-500'

    const confidenceLabel =
        confidence === null ? ''
        : confidence > 0.75 ? 'High'
        : confidence > 0.45 ? 'Medium'
        : 'Low'

    return (
        <div className="bg-[var(--bg-card)] rounded-2xl p-5 border border-[var(--border-color)] space-y-4 transition-colors duration-300">
            {/* Header */}
            <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                    <FileText size={18} className="text-[var(--primary-purple)]" />
                    <span className="text-sm font-black text-[var(--primary-purple)] uppercase tracking-widest">
                        OCR Text Extraction
                    </span>
                </div>
                <button
                    onClick={runOCR}
                    disabled={!imageFile || loading}
                    className="px-4 py-1.5 bg-[var(--primary-purple)] text-white rounded-xl text-xs font-black uppercase tracking-widest
                               hover:opacity-90 disabled:opacity-40 disabled:cursor-not-allowed transition-all flex items-center gap-2"
                >
                    {loading
                        ? <><Loader2 size={14} className="animate-spin" /> Extracting…</>
                        : 'Extract Text'}
                </button>
            </div>

            {/* Confidence + Language badges */}
            {confidence !== null && !error && (
                <div className="flex items-center gap-4 text-xs">
                    <span className={`flex items-center gap-1 font-bold ${confidenceColor}`}>
                        <CheckCircle2 size={13} />
                        Confidence: {Math.round(confidence * 100)}% ({confidenceLabel})
                    </span>
                    {language && (
                        <span className="text-[var(--text-muted)] font-medium">
                            Language: {language === 'ur' ? '🇵🇰 Urdu' : language === 'mixed' ? '🌐 Mixed' : '🇬🇧 English'}
                        </span>
                    )}
                    {edited && (
                        <span className="flex items-center gap-1 text-amber-500 font-bold">
                            <Edit3 size={12} /> Edited
                        </span>
                    )}
                </div>
            )}

            {/* Rejected image (no text / irrelevant content) */}
            {error && errorKind === 'rejected' && (
                <div className="flex items-start gap-2.5 p-3.5 rounded-xl bg-rose-50 dark:bg-rose-900/15 border border-rose-200 dark:border-rose-800/40 text-rose-700 dark:text-rose-300 text-xs font-semibold">
                    <ShieldAlert size={16} className="mt-0.5 shrink-0 text-rose-500" />
                    <div className="space-y-1">
                        <p>{error}</p>
                        {rejectionReason && (
                            <p className="font-normal opacity-85">Reason: {rejectionReason}</p>
                        )}
                    </div>
                </div>
            )}

            {/* Server / network fallback notice */}
            {error && errorKind === 'warning' && (
                <div className="flex items-start gap-2 p-3 rounded-xl bg-amber-50 dark:bg-amber-900/10 border border-amber-200 dark:border-amber-900/20 text-amber-700 dark:text-amber-400 text-xs font-medium">
                    <AlertCircle size={14} className="mt-0.5 shrink-0 text-amber-500" />
                    <span>{error}</span>
                </div>
            )}

            {/* Extracted text editor */}
            {ocrText !== '' && !error && (
                <div className="space-y-1">
                    <p className="text-[10px] font-black text-[var(--text-muted)] uppercase tracking-widest">
                        Extracted Text (editable — correct any errors before submitting)
                    </p>
                    <textarea
                        value={ocrText}
                        onChange={handleTextChange}
                        rows={5}
                        className="w-full p-3 text-sm rounded-xl border border-[var(--border-color)]
                                   bg-[var(--bg-cream)] font-mono resize-y text-[var(--text-dark)]
                                   focus:outline-none focus:ring-2 focus:ring-[var(--primary-purple)]/30
                                   transition-all"
                    />
                </div>
            )}

            {/* Empty state hint */}
            {!ocrText && !loading && !error && (
                <p className="text-xs text-[var(--text-muted)] font-medium italic">
                    Click "Extract Text" to extract and validate printed text from your uploaded image.
                    Supports English and Urdu for CAIE O-Level subjects.
                </p>
            )}
        </div>
    )
}
