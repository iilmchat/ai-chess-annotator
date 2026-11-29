import {
  useEffect,
  useRef,
  useState,
  type KeyboardEvent as ReactKeyboardEvent,
} from "react";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";

import { logoutAllUser, logoutUser } from "../api";
import { useAuthStore } from "../stores/authStore";

/**
 * Выпадающее меню профиля в шапке (KI-055).
 *
 * Пункты: обычный выход и «Выйти со всех устройств» (`POST /auth/logout-all`
 * отзывает все refresh-токены пользователя). Меню закрывается по клику вне
 * и по Escape; после выхода сессия очищается и происходит редирект на
 * `/login`.
 */
export function ProfileMenu() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const user = useAuthStore((state) => state.user);
  const [open, setOpen] = useState(false);
  const [activeIndex, setActiveIndex] = useState(0);
  const containerRef = useRef<HTMLDivElement | null>(null);
  const triggerRef = useRef<HTMLButtonElement | null>(null);
  const itemRefs = useRef<Array<HTMLButtonElement | null>>([]);

  useEffect(() => {
    if (!open) {
      return;
    }
    function handlePointerDown(event: MouseEvent) {
      const target = event.target;
      if (
        target instanceof Node &&
        containerRef.current &&
        !containerRef.current.contains(target)
      ) {
        setOpen(false);
      }
    }
    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setOpen(false);
        triggerRef.current?.focus();
      }
    }
    document.addEventListener("mousedown", handlePointerDown);
    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("mousedown", handlePointerDown);
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, [open]);

  useEffect(() => {
    if (!open) {
      return;
    }
    itemRefs.current[activeIndex]?.focus();
  }, [open, activeIndex]);

  function handleTriggerKeyDown(
    event: ReactKeyboardEvent<HTMLButtonElement>,
  ) {
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      setActiveIndex(event.key === "ArrowDown" ? 0 : 2);
      setOpen(true);
    }
  }

  function handleMenuKeyDown(event: ReactKeyboardEvent<HTMLDivElement>) {
    const count = 3;
    switch (event.key) {
      case "ArrowDown":
        event.preventDefault();
        setActiveIndex((index) => (index + 1) % count);
        break;
      case "ArrowUp":
        event.preventDefault();
        setActiveIndex((index) => (index - 1 + count) % count);
        break;
      case "Home":
        event.preventDefault();
        setActiveIndex(0);
        break;
      case "End":
        event.preventDefault();
        setActiveIndex(count - 1);
        break;
      case "Escape":
        event.preventDefault();
        setOpen(false);
        triggerRef.current?.focus();
        break;
      case "Tab":
        setOpen(false);
        break;
      default:
        break;
    }
  }

  async function signOut(allDevices: boolean) {
    setOpen(false);
    if (allDevices) {
      await logoutAllUser();
    } else {
      await logoutUser();
    }
    navigate("/login", { replace: true });
  }

  return (
    <div className="profile-menu" ref={containerRef}>
      <button
        ref={triggerRef}
        type="button"
        className="button button--ghost button--small profile-menu__trigger"
        aria-haspopup="menu"
        aria-expanded={open}
        aria-controls={open ? "profile-menu" : undefined}
        onKeyDown={handleTriggerKeyDown}
        onClick={() => {
          setActiveIndex(0);
          setOpen((value) => !value);
        }}
      >
        <span className="profile-menu__label" title={user?.email}>
          {t("auth.loggedInAs", { email: user?.email ?? t("auth.guest") })}
        </span>
        <span className="profile-menu__caret" aria-hidden="true">
          ▾
        </span>
      </button>

      {open ? (
        <div
          id="profile-menu"
          className="profile-menu__list"
          role="menu"
          aria-label={t("auth.profileMenu")}
          onKeyDown={handleMenuKeyDown}
        >
          <button
            type="button"
            ref={(element) => {
              itemRefs.current[0] = element;
            }}
            role="menuitem"
            tabIndex={activeIndex === 0 ? 0 : -1}
            className="profile-menu__item"
            data-testid="profile-menu-link"
            onClick={() => {
              setOpen(false);
              navigate("/profile");
            }}
          >
            {t("profile.menu")}
          </button>
          <button
            type="button"
            ref={(element) => {
              itemRefs.current[1] = element;
            }}
            role="menuitem"
            tabIndex={activeIndex === 1 ? 0 : -1}
            className="profile-menu__item"
            onClick={() => {
              void signOut(false);
            }}
          >
            {t("auth.logout")}
          </button>
          <button
            type="button"
            ref={(element) => {
              itemRefs.current[2] = element;
            }}
            role="menuitem"
            tabIndex={activeIndex === 2 ? 0 : -1}
            className="profile-menu__item profile-menu__item--danger"
            onClick={() => {
              void signOut(true);
            }}
          >
            {t("auth.logoutAll")}
          </button>
        </div>
      ) : null}
    </div>
  );
}
