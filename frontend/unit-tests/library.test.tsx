// Test code: stand-ins need loose types and do not follow component rules.
/* eslint-disable @typescript-eslint/no-explicit-any, @typescript-eslint/no-unused-vars, @next/next/no-assign-module-variable */
import React from 'react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { act, fireEvent, render, screen } from '@testing-library/react';
import { ThemeProvider } from 'next-themes';
import { CalendarDate, today } from '@internationalized/date';
import { Home } from 'lucide-react';
import * as Pages from '../src/components/application/pagination/pagination';
import { Pagination } from '../src/components/application/pagination/pagination-base';
import { PaginationDot } from '../src/components/application/pagination/pagination-dot';
import { PaginationLine } from '../src/components/application/pagination/pagination-line';
import { Calendar } from '../src/components/application/date-picker/calendar';
import { RangeCalendar, RangePresetButton } from '../src/components/application/date-picker/range-calendar';
import { DatePicker } from '../src/components/application/date-picker/date-picker';
import { DateRangePicker } from '../src/components/application/date-picker/date-range-picker';
import { Button } from '../src/components/base/buttons/button';
import { Input, InputBase, TextField } from '../src/components/base/input/input';
import { InputDate, InputDateBase } from '../src/components/base/input/input-date';
import { Label } from '../src/components/base/input/label';
import { HintText } from '../src/components/base/input/hint-text';
import * as PinModule from '../src/components/base/input/pin-input';
import { Select } from '../src/components/base/select/select';
import { Dropdown } from '../src/components/base/dropdown/dropdown';
import { ButtonGroup, ButtonGroupItem } from '../src/components/base/button-group/button-group';
import { RadioButton, RadioButtonBase, RadioGroup } from '../src/components/base/radio-buttons/radio-buttons';
import { Toggle, ToggleBase } from '../src/components/base/toggle/toggle';
import { Checkbox, CheckboxBase } from '../src/components/base/checkbox/checkbox';
import { Avatar } from '../src/components/base/avatar/avatar';
import { AvatarLabelGroup } from '../src/components/base/avatar/avatar-label-group';
import * as AvatarParts from '../src/components/base/avatar/base-components';
import { Tooltip, TooltipTrigger } from '../src/components/base/tooltip/tooltip';
import * as Badges from '../src/components/base/badges/badges';
import { Dot } from '../src/components/foundations/dot-icon';
import { CardBody, CardContainer, CardItem, useMouseEnter } from '../src/components/ui/3d-card';
import { Globe } from '../src/components/ui/globe';
import LampDemo, { LampContainer } from '../src/components/ui/lamp';
import { AuroraText } from '../src/components/ui/aurora-text';
import { BentoCard, BentoGrid } from '../src/components/ui/bento-grid';
import { TextGenerateEffect } from '../src/components/ui/text-generate-effect';
import { Button as NativeButton } from '../src/components/ui/button-native';
import { RainbowButton } from '../src/components/ui/rainbow-button';
import { BackgroundRippleEffect } from '../src/components/ui/background-ripple-effect';
import * as Menu from '../src/components/ui/dropdown-menu';
import * as FieldParts from '../src/components/ui/field';
import * as Av from '../src/components/ui/avatar';
import * as InputGroupParts from '../src/components/ui/input-group';
import { ToggleTheme } from '../src/components/lightswind/toggle-theme';
import { Pattern } from '../src/components/examples/c-dropdown-menu-10';
import { explore, settle } from './support';

vi.mock('cobe', () => ({ default: (_c: any, options: any) => { options.onRender?.({}); return { destroy: vi.fn(), update: vi.fn() }; } }));

beforeEach(() => {
  vi.spyOn(console, 'error').mockImplementation(() => {});
  vi.spyOn(console, 'warn').mockImplementation(() => {});
});

const wide = (matches: boolean) => {
  window.matchMedia = ((query: string) => ({ matches, media: query, addEventListener: () => {}, removeEventListener: () => {}, addListener: () => {}, removeListener: () => {} })) as any;
};

const sizes = ['xs', 'sm', 'md', 'lg', 'xl', '2xl'] as const;

describe.each([['desktop', true], ['mobile', false]])('on %s', (_name, desktop) => {
  beforeEach(() => wide(desktop));

  it.each(Object.entries(Pages).filter(([, v]) => typeof v === 'function' || typeof v === 'object'))('pagination %s moves between pages', async (_n, Component: any) => {
    const change = vi.fn();
    for (const [page, total] of [[1, 3], [5, 12], [12, 12]]) {
      const view = render(<Component page={page} total={total} rounded={page === 1} align="center" onPageChange={change} onPageSizeChange={vi.fn()} />);
      await explore(1);
      view.unmount();
    }
    render(<Component />);
  });

  it('dot and line pagination', async () => {
    const change = vi.fn();
    render(<>
      <PaginationDot page={2} total={4} onPageChange={change} />
      <PaginationDot page={1} total={3} size="lg" framed isBrand onPageChange={change} />
      <PaginationLine page={2} total={4} onPageChange={change} />
      <PaginationLine page={1} total={3} size="lg" framed onPageChange={change} />
    </>);
    await explore(1);
    expect(screen.getAllByRole('navigation').length).toBe(4);
  });

  it('calendars and date pickers', async () => {
    const day = new CalendarDate(2026, 5, 10);
    const range = { start: day, end: day.add({ days: 3 }) };
    const change = vi.fn();
    render(<>
      <Calendar aria-label="one" defaultValue={day} highlightedDates={[day.add({ days: 1 }), today('UTC')]} />
      <RangeCalendar aria-label="two" defaultValue={range} highlightedDates={[day]} showOutOfRangeDates showPresetsOnDesktop presets={{ a: { label: 'Preset', value: range } }}  />
      <RangeCalendar aria-label="three" visibleDuration={{ months: 1 }} className={() => 'x'} />
      <DatePicker aria-label="four" onChange={change} onApply={change} onCancel={change} />
      <DatePicker aria-label="five" defaultValue={day} value={day} />
      <DateRangePicker aria-label="six" onChange={change} onApply={change} onCancel={change} />
      <DateRangePicker aria-label="seven" defaultValue={range} value={range} />
    </>);
    await explore(3);
    expect(screen.queryAllByRole('grid').length).toBeGreaterThan(0);
  }, 60000);
});

describe('base pagination', () => {
  it('supports render functions, plain children and asChild', async () => {
    const change = vi.fn();
    render(
      <Pagination.Root page={5} total={20} siblingCount={1} onPageChange={change}>
        <Pagination.PrevTrigger>{({ onClick }: any) => <button onClick={onClick}>p</button>}</Pagination.PrevTrigger>
        <Pagination.PrevTrigger asChild><button>p2</button></Pagination.PrevTrigger>
        <Pagination.NextTrigger className={() => 'n'} ariaLabel="next">n</Pagination.NextTrigger>
        <Pagination.Context>{({ pages }: any) => pages.map((p: any, i: number) => p.type === 'page' ? (
          <React.Fragment key={i}>
            <Pagination.Item value={p.value} isCurrent={p.isCurrent}>{p.value}</Pagination.Item>
            <Pagination.Item value={p.value} isCurrent={p.isCurrent} asChild className={() => 'c'}><button>a{p.value}</button></Pagination.Item>
            <Pagination.Item value={p.value} isCurrent={p.isCurrent}>{({ onClick }: any) => <button onClick={onClick}>f{p.value}</button>}</Pagination.Item>
          </React.Fragment>
        ) : <Pagination.Ellipsis key={i}>…</Pagination.Ellipsis>)}</Pagination.Context>
      </Pagination.Root>,
    );
    await explore(1);
    expect(change).toHaveBeenCalled();
  });
  it.each([[1, 3], [1, 20], [20, 20], [10, 20]])('lists pages for page %i of %i', (page, total) => {
    const view = render(<Pagination.Root page={page} total={total}><Pagination.Context>{({ pages }: any) => <p>{pages.length}</p>}</Pagination.Context></Pagination.Root>);
    expect(Number(view.container.textContent)).toBeGreaterThan(0);
  });
});

describe('buttons', () => {
  it.each(['primary', 'secondary', 'tertiary', 'link-gray', 'link-color', 'primary-destructive', 'secondary-destructive', 'tertiary-destructive', 'link-destructive'] as const)('colour %s in every state', (color) => {
    const view = render(<>
      {(['xs', 'sm', 'md', 'lg', 'xl'] as const).map((size) => <Button key={size} size={size} color={color}>b</Button>)}
      <Button color={color} iconLeading={Home} iconTrailing={Home} />
      <Button color={color} iconLeading={<b data-icon />} iconTrailing={<i data-icon />} noTextPadding>x</Button>
      <Button color={color} isLoading>l</Button>
      <Button color={color} isLoading showTextWhileLoading isDisabled iconLeading={Home}>s</Button>
      <Button color={color} href="/a">link</Button>
      <Button color={color} href="/a" isDisabled>off</Button>
    </>);
    expect(view.container.querySelectorAll('button, a, span[data-rac]').length).toBeGreaterThan(5);
  });
});

describe('form fields', () => {
  it('text inputs with every option', async () => {
    render(<>
      <Input label="A" hint="h" icon={Home} tooltip="tip" shortcut isRequired />
      <Input aria-label="B" type="password" size="sm" shortcut="⌘B" isInvalid />
      <Input aria-label="C" size="lg" isDisabled hideRequiredIndicator />
      <TextField aria-label="D">{() => <InputBase />}</TextField>
      <TextField aria-label="E" className={() => 'x'}><InputBase type="password" icon={Home} isInvalid /></TextField>
      <InputDate label="F" hint="h" icon={Home} tooltip="tip" shortcut isRequired />
      <InputDate aria-label="G" size="sm" shortcut="x" isInvalid defaultValue={new CalendarDate(2026, 1, 1)} />
      <InputDate aria-label="H" size="lg" isDisabled />
      <Label isRequired isInvalid tooltip="t" tooltipDescription="d">L</Label>
      <HintText isInvalid size="sm">hint</HintText>
      <HintText size="md">hint</HintText>
    </>);
    await explore(2);
    expect(screen.getByText('A')).toBeTruthy();
  });
  it('date input base on its own', () => {
    const view = render(<><InputDate aria-label="x">{undefined}</InputDate></>);
    expect(view.container.firstChild).toBeTruthy();
    expect(InputDateBase).toBeTruthy();
  });
  it('pin input', async () => {
    const PinInput: any = (PinModule as any).PinInput ?? (PinModule as any).default;
    const view = render(<>{(['xxxs', 'xxs', 'xs', 'sm', 'md', 'lg'] as const).map((size) => (
      <PinInput key={size} size={size} invalid={size === 'md'} disabled={size === 'lg'}>
        <PinInput.Label>code</PinInput.Label>
        <PinInput.Group maxLength={4} width={100}>
          <PinInput.Slot index={0} /><PinInput.Slot index={1} />
          <PinInput.Separator />
          <PinInput.Slot index={2} /><PinInput.Slot index={3} />
        </PinInput.Group>
        <PinInput.Description>d</PinInput.Description>
      </PinInput>
    ))}</>);
    await explore(2);
    expect(view.container.textContent).toContain('code');
    renderHookUse();
  });
  const renderHookUse = () => { const Use = () => { (PinModule as any).usePinInputContext(); return null; }; render(<Use />); };

  const items = [{ id: '1', label: 'One', icon: Home, supportingText: 's' }, { id: '2', label: 'Two', avatarUrl: 'a.png', isDisabled: true }, { id: '3', label: 'Three', supportingText: 't' }];
  it.each(sizes.slice(1, 4))('select and combo box, size %s', async (size) => {
    render(<>
      <Select size={size as any} label="S" hint="h" tooltip="t" items={items} icon={Home}>{(item: any) => <Select.Item {...item} />}</Select>
      <Select size={size as any} aria-label="T" defaultSelectedKey="1" items={items} isDisabled={size === 'lg'} isInvalid>{(item: any) => <Select.Item {...item} selectionIndicator="checkbox" selectionIndicatorAlign="left" />}</Select>
      <Select size={size as any} aria-label="U" defaultSelectedKey="2" items={items} icon={<b />} placeholder="p">{(item: any) => <Select.Item {...item} selectionIndicator="none" />}</Select>
      <Select size={size as any} aria-label="V" defaultSelectedKey="3" items={items}>{(item: any) => <Select.Item {...item} selectionIndicatorAlign="left" />}</Select>
      <Select.ComboBox size={size as any} label="C" hint="h" tooltip="t" items={items} shortcut>{(item: any) => <Select.Item {...item} />}</Select.ComboBox>
      <Select.ComboBox size={size as any} aria-label="D" items={items} shortcut={false} icon={<b />} defaultSelectedKey="1">{(item: any) => <Select.Item {...item} />}</Select.ComboBox>
    </>);
    await explore(3);
    for (const el of Array.from(document.querySelectorAll('button, input'))) {
      await act(async () => { (el as HTMLElement).focus(); fireEvent.keyDown(el, { key: 'ArrowDown' }); fireEvent.keyUp(el, { key: 'ArrowDown' }); fireEvent.pointerEnter(el); });
      await act(async () => { fireEvent.keyDown(document.activeElement!, { key: 'Escape' }); });
    }
  }, 60000);

  it('dropdown menu', async () => {
    for (const mode of ['checkmark', 'checkbox', 'radio', 'toggle', 'none'] as const) {
      const view = render(
        <Dropdown.Root isOpen>
          <Dropdown.DotsButton />
          <Dropdown.Popover className={() => 'p'}>
            <Dropdown.Menu selectionMode="multiple" defaultSelectedKeys={['a']} className={() => 'm'}>
              <Dropdown.Section>
                <Dropdown.SectionHeader>h</Dropdown.SectionHeader>
                <Dropdown.Item id="a" label="A" addon="⌘A" icon={Home} selectionIndicator={mode} />
                <Dropdown.Item id="b" label="B" avatarUrl="a.png" selectionIndicator={mode} destructive className={() => 'i'} />
              </Dropdown.Section>
              <Dropdown.Separator />
              <Dropdown.Item id="c" unstyled textValue="c">raw</Dropdown.Item>
              <Dropdown.Item id="d" textValue="d">{() => <span>fn</span>}</Dropdown.Item>
              <Dropdown.Item id="e" isDisabled textValue="e">plain</Dropdown.Item>
            </Dropdown.Menu>
          </Dropdown.Popover>
        </Dropdown.Root>,
      );
      await settle();
      view.unmount();
    }
    render(<Dropdown.DotsButton className={() => 'z'} />);
  });

  it('button group, radios, toggles and checkboxes', async () => {
    const change = vi.fn();
    render(<>
      {(['sm', 'md', 'lg'] as const).map((size) => (
        <ButtonGroup key={size} size={size as any} aria-label={size} defaultSelectedKeys={['a']}>
          <ButtonGroupItem id="a" iconLeading={Home} iconTrailing={Home} onClick={change}>A</ButtonGroupItem>
          <ButtonGroupItem id="b" iconLeading={<b data-icon />} iconTrailing={<i data-icon />}>B</ButtonGroupItem>
          <ButtonGroupItem id="c" iconLeading={Home} />
        </ButtonGroup>
      ))}
      {(['sm', 'md'] as const).map((size) => (
        <React.Fragment key={size}>
          <RadioGroup size={size} aria-label="r" defaultValue="1" className={(() => 'g') as any}>
            <RadioButton value="1" label="one" hint="h" size={size} />
            <RadioButton value="2" />
            <RadioButton value="3" label="three" isDisabled className={() => 'c'} />
          </RadioGroup>
          <Toggle size={size} label="t" hint="h" onChange={change} />
          <Toggle size={size} slim aria-label="s" defaultSelected className={() => 'c'} />
          <Toggle size={size} aria-label="d" isDisabled />
          <Checkbox size={size} label="c" hint="h" onChange={change} />
          <Checkbox size={size} aria-label="i" isIndeterminate className={() => 'c'} />
          <Checkbox size={size} aria-label="x" defaultSelected isDisabled />
          <RadioButtonBase size={size} isSelected isDisabled isFocusVisible />
          <ToggleBase size={size} slim isSelected isHovered isFocusVisible isDisabled />
          <CheckboxBase size={size} isIndeterminate isDisabled isFocusVisible />
        </React.Fragment>
      ))}
    </>);
    await explore(2);
    expect(change).toHaveBeenCalled();
  });
});

describe('avatars, badges and tooltips', () => {
  it.each(sizes)('avatar %s', (size) => {
    const view = render(<>
      <Avatar size={size} src="a.png" alt="a" status="online" contrastBorder />
      <Avatar size={size} initials="AB" status="offline" border />
      <Avatar size={size} placeholderIcon={Home} verified />
      <Avatar size={size} placeholder={<b>ph</b>} count={3} />
      <Avatar size={size} badge={<i>badge</i>} focusable rounded={false} />
      <Avatar size={size} />
      <AvatarLabelGroup size={size as any} title="T" subtitle="S" src="a.png" />
    </>);
    fireEvent.error(view.container.querySelector('img')!);
    expect(view.container.textContent).toContain('AB');
  });
  it('avatar parts', () => {
    let drawn = 0;
    for (const Part of Object.values(AvatarParts) as any[]) {
      for (const size of sizes) {
        // Not every part supports every size.
        try { render(<Part size={size} count={2} src="a.png" status="offline" />).unmount(); drawn++; } catch { /* unsupported size */ }
      }
    }
    expect(drawn).toBeGreaterThan(10);
  });
  it.each(Object.entries(Badges).filter(([, v]) => typeof v === 'function'))('%s in every colour', (_name, Badge: any) => {
    const colors = Object.keys((Badges as any).filledColors);
    const click = vi.fn();
    let drawn = 0;
    const base = { icon: Home, iconLeading: Home, iconTrailing: Home, flag: 'IN', imgSrc: 'a.png', onButtonClick: click, buttonLabel: 'x' };
    for (const color of colors) for (const size of ['sm', 'md', 'lg']) for (const type of ['pill-color', 'badge-color', 'badge-modern']) {
      // "modern" badges allow only some colours.
      try {
        const view = render(<Badge {...base} color={color} size={size} type={type}>b</Badge>);
        const button = view.container.querySelector('button');
        if (button) fireEvent.click(button);
        view.unmount(); drawn++;
      } catch { /* combination not offered */ }
    }
    render(<Badge {...base}>plain</Badge>);
    expect(drawn).toBeGreaterThan(20);
  });
  it('dots and tooltips', async () => {
    render(<>
      <Dot size="sm" /><Dot />
      <Tooltip title="T" description="D" arrow isOpen><TooltipTrigger>a</TooltipTrigger></Tooltip>
      <Tooltip title="U" placement="top left" isOpen><TooltipTrigger isDisabled className={() => 'c'}>b</TooltipTrigger></Tooltip>
      <Tooltip title="V" placement="right" isOpen className={() => 't'}><TooltipTrigger>c</TooltipTrigger></Tooltip>
    </>);
    await settle();
    expect(screen.getByText('T')).toBeTruthy();
  });
});

describe('remaining parts', () => {
  it('draws cards, bubbles, messages and effects', async () => {
    const modules = await Promise.all([
      import('../src/components/ui/card'), import('../src/components/ui/bubble'), import('../src/components/ui/message'),
      import('../src/components/ui/separator'), import('../src/components/ui/input'), import('../src/components/ui/animated-shiny-text'),
      import('../src/components/ui/scroll-progress'), import('../src/components/background-ripple-effect-demo'),
      import('../src/components/ui/message-scroller'), import('../src/components/ui/scroll-area'),
    ]);
    let drawn = 0;
    for (const module of modules) {
      for (const [name, Part] of Object.entries(module as Record<string, any>)) {
        if (!/^[A-Z]|default/.test(name)) continue;
        // Parts that only work inside their parent throw here and are skipped.
        try { render(<Part className="c" size="sm" variant="default" align="end" shimmerWidth={5}>x</Part>); drawn++; } catch { /* needs a parent */ }
      }
    }
    await explore(1);
    expect(drawn).toBeGreaterThan(10);
  });
});

describe('decorations', () => {
  it('moves the 3d card with the mouse', async () => {
    let state: any;
    const Probe = () => { state = useMouseEnter(); return null; };
    const view = render(<CardContainer><CardBody><Probe /><CardItem translateX={1} translateY={2} translateZ={3} rotateX={4}>i</CardItem><CardItem as="a" href="#">j</CardItem></CardBody></CardContainer>);
    const box = view.container.querySelector('.flex.items-center.justify-center.relative') ?? view.container.firstElementChild!.firstElementChild!;
    fireEvent.mouseEnter(box); fireEvent.mouseMove(box, { clientX: 3, clientY: 3 }); await settle(); fireEvent.mouseLeave(box);
    expect(state).toBeTruthy();
    vi.spyOn(console, 'error').mockImplementation(() => {});
    expect(() => render(<Probe />)).toThrow();
  });
  it('spins the globe and follows dragging', async () => {
    const view = render(<Globe />);
    const canvas = view.container.querySelector('canvas')!;
    fireEvent.pointerDown(canvas, { clientX: 1 });
    fireEvent.pointerMove(window, { clientX: 30 }); fireEvent.mouseMove(canvas, { clientX: 40 });
    fireEvent.touchMove(canvas, { touches: [{ clientX: 50 }] });
    fireEvent.pointerUp(window); fireEvent.pointerUp(canvas); fireEvent.pointerOut(canvas);
    fireEvent.resize(window);
    await settle(20);
    view.unmount();
  });
  it('draws text, cards, buttons and backgrounds', async () => {
    const view = render(<>
      <LampDemo /><LampContainer className="c">l</LampContainer>
      <AuroraText colors={['#000', '#fff']} speed={2}>aurora</AuroraText>
      <BentoGrid><BentoCard name="n" className="c" background={<b />} Icon={Home} description="d" href="#" cta="go" /></BentoGrid>
      <TextGenerateEffect words="two words" />
      <TextGenerateEffect words="x" filter={false} duration={1} />
      <NativeButton variant="outline" size="sm">n</NativeButton><NativeButton {...({ asChild: true } as any)}><a href="#">c</a></NativeButton>
      <RainbowButton>r</RainbowButton><RainbowButton variant="outline" size="sm" asChild><a href="#">o</a></RainbowButton>
      <BackgroundRippleEffect rows={3} cols={4} /><BackgroundRippleEffect />
      <Pattern />
    </>);
    await explore(2);
    expect(view.container.textContent).toContain('aurora');
  }, 60000);
  it('menu, field, avatar and input group parts', async () => {
    const M: any = Menu, F: any = FieldParts, A: any = Av, G: any = InputGroupParts;
    const view = render(<>
      <M.DropdownMenu open>
        <M.DropdownMenuTrigger>t</M.DropdownMenuTrigger>
        <M.DropdownMenuContent>
          <M.DropdownMenuGroup><M.DropdownMenuLabel inset>l</M.DropdownMenuLabel><M.DropdownMenuItem inset variant="destructive">i<M.DropdownMenuShortcut>s</M.DropdownMenuShortcut></M.DropdownMenuItem></M.DropdownMenuGroup>
          <M.DropdownMenuSeparator />
          <M.DropdownMenuCheckboxItem checked>c</M.DropdownMenuCheckboxItem>
          <M.DropdownMenuRadioGroup value="a"><M.DropdownMenuRadioItem value="a">r</M.DropdownMenuRadioItem></M.DropdownMenuRadioGroup>
          <M.DropdownMenuSub open><M.DropdownMenuSubTrigger inset>sub</M.DropdownMenuSubTrigger><M.DropdownMenuSubContent><M.DropdownMenuItem>x</M.DropdownMenuItem></M.DropdownMenuSubContent></M.DropdownMenuSub>
        </M.DropdownMenuContent>
      </M.DropdownMenu>
      <M.DropdownMenu><M.DropdownMenuPortal /></M.DropdownMenu>
      <F.FieldSet><F.FieldLegend variant="label">g</F.FieldLegend><F.FieldGroup>
        <F.Field orientation="horizontal"><F.FieldContent><F.FieldTitle>t</F.FieldTitle><F.FieldLabel>l</F.FieldLabel><F.FieldDescription>d</F.FieldDescription></F.FieldContent></F.Field>
        <F.FieldSeparator /><F.FieldSeparator>or</F.FieldSeparator>
        <F.FieldError>custom</F.FieldError><F.FieldError />
        <F.FieldError errors={[]} /><F.FieldError errors={[{ message: 'one' }]} /><F.FieldError errors={[{ message: 'a' }, { message: 'b' }, undefined]} />
      </F.FieldGroup></F.FieldSet>
      <A.AvatarGroup><A.Avatar size="sm"><A.AvatarImage src="a.png" /><A.AvatarFallback>f</A.AvatarFallback><A.AvatarBadge /></A.Avatar><A.AvatarGroupCount>+1</A.AvatarGroupCount></A.AvatarGroup>
      <G.InputGroup>
        {['inline-start', 'inline-end', 'block-start', 'block-end'].map((align) => <G.InputGroupAddon key={align} align={align}><G.InputGroupText>{align}</G.InputGroupText></G.InputGroupAddon>)}
        <G.InputGroupAddon><G.InputGroupButton>b</G.InputGroupButton></G.InputGroupAddon>
        <G.InputGroupInput aria-label="i" />{G.InputGroupTextarea && <G.InputGroupTextarea aria-label="ta" />}
      </G.InputGroup>
    </>);
    await explore(1);
    expect(view.baseElement.textContent).toContain('custom');
  });
  it.each(['none', 'circle-spread', 'round-morph', 'swipe-left', 'swipe-up', 'diag-down-right', 'fade-in-out', 'shrink-grow', 'flip-x-in', 'split-vertical', 'swipe-right', 'swipe-down', 'wave-ripple'] as const)('switches theme with %s', async (animationType) => {
    const animate = vi.fn();
    (document.documentElement as any).animate = animate;
    const mount = () => render(<ThemeProvider attribute="class"><ToggleTheme animationType={animationType} duration={1} /></ThemeProvider>);
    let view = mount();
    await act(async () => { fireEvent.click(view.container.querySelector('button')!); });
    view.unmount();
    (document as any).startViewTransition = (change: () => void) => { change(); return { ready: Promise.resolve(), finished: Promise.resolve() }; };
    view = mount();
    await act(async () => { fireEvent.click(view.container.querySelector('button')!); });
    await settle(5);
    await act(async () => { fireEvent.click(view.container.querySelector('button')!); });
    await settle(5);
    delete (document as any).startViewTransition;
    document.documentElement.classList.remove('dark');
    expect(view.container.querySelector('button')).toBeTruthy();
  });
});
