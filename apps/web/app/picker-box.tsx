"use client";

import { Combobox } from "@base-ui/react/combobox";
import { useEffect, useRef } from "react";
import type { Institution } from "./api";

type Props = { id: string; options: Institution[]; query: string; value: Institution | null;
  select: (item: Institution | null) => void; inputChanged: (value: string) => void };

export default function PickerBox({ id, options, query, value, select, inputChanged }: Props) {
  const field = useRef<HTMLInputElement>(null);
  useEffect(() => {
    // Preserve focus when the progressively loaded picker replaces its input.
    if (document.activeElement === document.body) field.current?.focus();
  }, []);
  return <Combobox.Root items={options} filter={null} value={value} defaultOpen
    inputValue={query} onValueChange={(item) => {
      inputChanged(item?.display_name ?? "");
      select(item);
    }}
    itemToStringLabel={(item) => item.display_name} isItemEqualToValue={(item, current) => item.id === current.id}
    onInputValueChange={(text, details) => {
      if (details.reason === "input-change") {
        inputChanged(text);
        if (value && text !== value.display_name) select(null);
      }
    }}>
    <Combobox.Input ref={field} id={id} autoComplete="off" placeholder="Type at least two letters" maxLength={128} />
    <Combobox.Portal><Combobox.Positioner sideOffset={4}><Combobox.Popup className="popup">
      <Combobox.List className="options">{(item: Institution) =>
        <Combobox.Item key={item.id} value={item} className="option">{item.display_name}
          <small>{item.city}, {item.country}</small>
        </Combobox.Item>}</Combobox.List>
    </Combobox.Popup></Combobox.Positioner></Combobox.Portal>
  </Combobox.Root>;
}
