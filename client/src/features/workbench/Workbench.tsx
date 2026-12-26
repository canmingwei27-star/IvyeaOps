import { Link } from "react-router-dom";
import { useAuth } from "../../App";
import Icon from "../../components/Icon";
import { classicSections } from "../../lib/navRegistry";
import "./Workbench.css";

export default function Workbench() {
  const { role, permissions } = useAuth();
  const sections = classicSections({ isAdmin: role === "admin", permissions });

  return (
    <div className="workbench-launcher">
      <h1>运营工作台</h1>
      {sections.map(({ title, items }) => (
        <section key={title}>
          <h2>{title}</h2>
          <div className="workbench-launcher-grid">
            {items.filter(({ to }) => to !== "/workbench").map(({ to, label, desc, icon }) => (
              <Link className="workbench-launcher-link" key={to} to={to}>
                <Icon name={icon} size={20} />
                <span>
                  <strong>{label}</strong>
                  {desc && <span className="workbench-launcher-description">{desc}</span>}
                </span>
              </Link>
            ))}
          </div>
        </section>
      ))}
    </div>
  );
}
