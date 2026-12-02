export default function PagePlaceholder({ title, todo }: { title: string; todo: string }) {
  return (
    <section>
      <h1>{title}</h1>
      <p className="muted">U izradi: {todo}</p>
    </section>
  )
}
