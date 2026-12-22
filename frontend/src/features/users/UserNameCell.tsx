import { Tag } from "@/components/ui/tag";

/**
 * Naam van een gebruiker in de lijst, met het label "jij" voor het eigen account. De spatie
 * vóór het label staat in de tekst zelf, zodat kopiëren en schermlezers "alex jij" geven en
 * geen "alexjij".
 */
export function UserNameCell({
  name,
  email,
  isMe,
  meLabel,
}: {
  name: string;
  email: string | null | undefined;
  isMe: boolean;
  meLabel: string;
}) {
  return (
    <>
      {name}
      {isMe && (
        <>
          {" "}
          <Tag className="ml-1">{meLabel}</Tag>
        </>
      )}
      {email && <div className="text-muted">{email}</div>}
    </>
  );
}
