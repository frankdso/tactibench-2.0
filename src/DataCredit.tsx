// StatsBomb asks anyone sharing work built on their open data to name them and show their logo.

export default function DataCredit() {
  return (
    <a className="data-credit" href="https://github.com/statsbomb/open-data" target="_blank" rel="noreferrer">
      <span>Event data from</span>
      <img src="/statsbomb-logo.png" alt="StatsBomb" width={144} height={23} />
    </a>
  )
}
