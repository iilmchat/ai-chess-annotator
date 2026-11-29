import { useEffect, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { Link, NavLink } from "react-router-dom";

import { selectIsAuthenticated, useAuthStore } from "../stores/authStore";
import { ProfileMenu } from "./ProfileMenu";
import { UsageBadge } from "./UsageBadge";

export function Layout({ children }: { children: ReactNode }) {
  const { t, i18n } = useTranslation();
  const isAuthenticated = useAuthStore(selectIsAuthenticated);

  // KI-072: `lang` документа должен следовать за языком интерфейса,
  // иначе скринридер читает английский текст русской фонетикой.
  useEffect(() => {
    document.documentElement.lang = i18n.language.startsWith("en")
      ? "en"
      : "ru";
  }, [i18n.language]);

  function changeLanguage(language: string) {
    void i18n.changeLanguage(language);
    if (typeof window !== "undefined") {
      window.localStorage.setItem("chess.lang", language);
    }
  }

  return (
    <div className="app">
      <a className="skip-link" href="#main-content">
        {t("nav.skipToContent")}
      </a>
      <header className="topbar">
        <div>
          <Link to="/" className="brand">
            <h1>{t("app.title")}</h1>
          </Link>
          <p className="topbar__subtitle">{t("app.subtitle")}</p>
          <nav className="topbar__nav" aria-label={t("nav.label")}>
            <NavLink to="/" end>
              {t("nav.home")}
            </NavLink>
            <NavLink to="/history">{t("nav.history")}</NavLink>
          </nav>
        </div>
        <div className="topbar__right">
          {isAuthenticated ? (
            <ProfileMenu />
          ) : (
            <NavLink
              to="/login"
              className="button button--ghost button--small auth-login-link"
            >
              {t("auth.loginLink")}
            </NavLink>
          )}
          {isAuthenticated ? <UsageBadge /> : null}
          <span className="badge">{t("app.badge")}</span>
          <div
            className="lang-switch"
            role="group"
            aria-label={t("nav.language")}
          >
            {(["ru", "en"] as const).map((language) => (
              <button
                key={language}
                type="button"
                className={`lang-switch__button ${
                  i18n.language === language
                    ? "lang-switch__button--active"
                    : ""
                }`}
                onClick={() => changeLanguage(language)}
              >
                {language.toUpperCase()}
              </button>
            ))}
          </div>
        </div>
      </header>

      <div id="main-content" tabIndex={-1}>
        {children}
      </div>

      <footer className="footer">
        <span>{t("app.footer")}</span>
        <span>{t("app.footerNote")}</span>
      </footer>
    </div>
  );
}
