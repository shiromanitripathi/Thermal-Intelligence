import { useEffect, useState } from "react";
import { NavLink } from "react-router-dom";
import {
    Activity,
    BrainCircuit,
    Flame,
    Map,
    Satellite,
} from "lucide-react";

import { getHealth } from "../services/api";

const navItems = [
    { label: "OVERVIEW", path: "/", icon: Activity },
    { label: "THERMAL MAP", path: "/map", icon: Map },
    { label: "EVENTS", path: "/events", icon: Flame },
    { label: "AI ANALYSIS", path: "/analysis", icon: BrainCircuit },
];

function Navbar() {
    const [apiStatus, setApiStatus] = useState("checking");

    useEffect(() => {
        let cancelled = false;

        getHealth()
            .then(() => {
                if (!cancelled) setApiStatus("online");
            })
            .catch(() => {
                if (!cancelled) setApiStatus("offline");
            });

        return () => {
            cancelled = true;
        };
    }, []);

    return (
        <header className="navbar">
            <div className="brand">
                <div className="brand-icon">
                    <Satellite size={21} />
                </div>

                <div>
                    <div className="brand-name">FIRMS</div>
                    <div className="brand-subtitle">THERMAL INTELLIGENCE</div>
                </div>
            </div>

            <nav className="nav-menu">
                {navItems.map((item) => {
                    const Icon = item.icon;
                    return (
                        <NavLink
                            key={item.path}
                            to={item.path}
                            end={item.path === "/"}
                            className={({ isActive }) =>
                                `nav-button ${isActive ? "active" : ""}`
                            }
                        >
                            <Icon size={16} />
                            <span>{item.label}</span>
                        </NavLink>
                    );
                })}
            </nav>

            <div className="system-status">
                <span className="status-dot" />
                <span>
                    {apiStatus === "online"
                        ? "API ONLINE"
                        : apiStatus === "offline"
                            ? "API OFFLINE"
                            : "CHECKING API"}
                </span>
                <span className="project-code">SIH26162</span>
            </div>
        </header>
    );
}

export default Navbar;
