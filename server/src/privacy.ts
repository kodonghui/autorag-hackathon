/** The four data classes in SPEC-02. Dates, PO numbers and prices are not account numbers. */
export function redact(text: string): string {
  return text
    .replace(/\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b/gi, '[이메일]')
    .replace(/(?<!\d)\d{6}[\s-]?[1-8]\d{6}(?!\d)/g, '[주민번호]')
    .replace(/(?<!\d)(?:\+82[\s.-]?(?:0)?|0)(?:1[016789]|2|[3-6][1-5]|70|80)[\s.-]?\d{3,4}[\s.-]?\d{4}(?!\d)/g, '[전화]')
    .replace(/((?:계좌(?:번호)?|account(?:\s+number)?)\s*[:：|]?\s*)\d[\d\s-]{8,22}\d/gi, '$1[계좌]')
    .replace(/(?<![\d-])\d{3,6}-\d{2,6}-\d{4,8}(?:-\d{1,6})?(?![\d-])/g, '[계좌]');
}
