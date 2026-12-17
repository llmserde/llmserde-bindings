import { parseWithReport } from '../report'
const result = parseWithReport('{"a":1}', value => {
  if (typeof value !== 'object' || value === null || !('a' in value) || typeof value.a !== 'number') throw new Error('a')
  return value.a
})
if (result.status === 'accepted') {
  const typed: number = result.value
  // @ts-expect-error inference must not silently become any
  const wrong: string = result.value
  void typed; void wrong
}
const generic = parseWithReport('42')
if (generic.status === 'accepted') {
  // @ts-expect-error unvalidated generic JSON must remain unknown
  const unchecked: number = generic.value
  void unchecked
}

// @ts-expect-error asynchronous validation is not supported by this synchronous API
parseWithReport("42", async value => value)

// @ts-expect-error async generators defer validation and are not supported
parseWithReport("42", async function* () { yield 42 })
// Ordinary synchronous return values can be lazy; their bodies are not run here.
parseWithReport("42", function* () { yield 42 })
