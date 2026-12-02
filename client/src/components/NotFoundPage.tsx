import { Link } from 'react-router'

export default function NotFoundPage() {
  return (
    <section>
      <h1>Stranica ne postoji</h1>
      <Link to="/">Nazad na početnu</Link>
    </section>
  )
}
