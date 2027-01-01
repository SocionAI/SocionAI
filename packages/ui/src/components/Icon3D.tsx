import * as React from "react";

/**
 * Fluent 3D emoji icon registry — matches the approved icon design language
 * (glossy dimensional glyphs). Assets live in `icons3d/` and are imported so
 * the bundler fingerprints them; consumers pick icons by semantic name.
 */
import palette from "../icons3d/palette.png";
import calendar from "../icons3d/calendar.png";
import pin from "../icons3d/pin.png";
import check from "../icons3d/check.png";
import inbox from "../icons3d/inbox.png";
import users from "../icons3d/users.png";
import robot from "../icons3d/robot.png";
import phone from "../icons3d/phone.png";
import search from "../icons3d/search.png";
import chart from "../icons3d/chart.png";
import shield from "../icons3d/shield.png";
import mobile from "../icons3d/mobile.png";
import star from "../icons3d/star.png";
import doc from "../icons3d/doc.png";
import mail from "../icons3d/mail.png";
import chat from "../icons3d/chat.png";
import megaphone from "../icons3d/megaphone.png";
import globe from "../icons3d/globe.png";
import shop from "../icons3d/shop.png";
import sparkles from "../icons3d/sparkles.png";
import hourglass from "../icons3d/hourglass.png";
import video from "../icons3d/video.png";
import camera from "../icons3d/camera.png";
import gear from "../icons3d/gear.png";
import rocket from "../icons3d/rocket.png";
import bulb from "../icons3d/bulb.png";
import money from "../icons3d/money.png";
import chartbar from "../icons3d/chartbar.png";
import key from "../icons3d/key.png";
import book from "../icons3d/book.png";
import ticket from "../icons3d/ticket.png";
import trophy from "../icons3d/trophy.png";
import bell from "../icons3d/bell.png";
import compass from "../icons3d/compass.png";
import magic from "../icons3d/magic.png";

type IconSource = string | { src: string };

const ICON_SOURCES: Record<string, IconSource> = {
  palette,
  calendar,
  pin,
  check,
  inbox,
  users,
  robot,
  phone,
  search,
  chart,
  shield,
  mobile,
  star,
  doc,
  mail,
  chat,
  megaphone,
  globe,
  shop,
  sparkles,
  hourglass,
  video,
  camera,
  gear,
  rocket,
  bulb,
  money,
  chartbar,
  key,
  book,
  ticket,
  trophy,
  bell,
  compass,
  magic,
};

export type Icon3DName = string;

export interface Icon3DProps {
  /** Registry key (e.g. "palette", "rocket"). */
  name: Icon3DName;
  /** Rendered edge length as a CSS class (e.g. "h-12 w-12"). */
  size?: string;
  alt?: string;
  className?: string;
}

/**
 * Glossy 3D-style icon. Use for feature cards, category tiles, empty-state
 * art and other decorative iconography across web + mobile surfaces.
 */
export function Icon3D({
  name,
  size = "h-12 w-12",
  alt = "",
  className = "",
}: Icon3DProps): React.ReactElement {
  const raw = ICON_SOURCES[name] ?? ICON_SOURCES.sparkles ?? "";
  const src = typeof raw === "string" ? raw : raw.src;
  return (
    <img
      src={src}
      alt={alt}
      aria-hidden={alt ? undefined : true}
      loading="lazy"
      decoding="async"
      className={[size, "object-contain select-none", className]
        .filter(Boolean)
        .join(" ")}
      draggable={false}
    />
  );
}