// SPDX-License-Identifier: BSD-2-Clause
#include "LaginaCommands.h"
#include "Internationalization/Regex.h"

FString LaginaCommands::Normalize(const FString& Text)
{
    FString Words=FText::FromString(Text).ToLower().ToString();
    Words.ReplaceInline(TEXT("’"),TEXT("'"));
    Words.ReplaceInline(TEXT("'"),TEXT(""));
    // Locale-dependent IsAlnum can erase non-Latin stop words on macOS.
    // ICU retains Unicode letters, numbers and combining marks (e.g. Hindi).
    static const FRegexPattern WordPattern(TEXT("[\\p{L}\\p{N}\\p{M}]+"));
    FRegexMatcher Matcher(WordPattern,Words);TArray<FString> Tokens;
    while(Matcher.FindNext())Tokens.Add(Matcher.GetCaptureGroup(0));
    Words=FString::Join(Tokens,TEXT(" "));
    for(const TCHAR* Prefix : {TEXT("please "),TEXT("can you "),TEXT("could you "),TEXT("would you ")})
        if(Words.StartsWith(Prefix)) Words.RightChopInline(FCString::Strlen(Prefix));
    if(Words.StartsWith(TEXT("please "))) Words.RightChopInline(7);
    if(Words.EndsWith(TEXT(" please"))) Words.LeftChopInline(7);
    return Words;
}

bool LaginaCommands::IsNegated(const FString& Words)
{
    const FString Padded=TEXT(" ")+Words+TEXT(" ");
    for(const TCHAR* Token : {TEXT("dont"),TEXT("not"),TEXT("never"),TEXT("do not")})
        if(Padded.Contains(FString(TEXT(" "))+Token+TEXT(" "))) return true;
    return false;
}

ELaginaCommand LaginaCommands::Parse(const FString& Text)
{
    const FString W=Normalize(Text);
    if(W.IsEmpty())return ELaginaCommand::None;
    if(IsNegated(W)) return ELaginaCommand::None;
    auto Is=[&](std::initializer_list<const TCHAR*> Phrases)
    {for(const TCHAR* Phrase : Phrases) if(W==Normalize(Phrase))return true;return false;};
    // Whole phrases keep ordinary conversation from triggering direct locomotion.
    if(Is({TEXT("stop"),TEXT("stop here"),TEXT("stop walking"),TEXT("stop running"),TEXT("stop moving"),TEXT("stop now"),TEXT("wait"),TEXT("cancel"),TEXT("halt"),
        TEXT("fermati"),TEXT("ferma"),TEXT("basta"),TEXT("aspetta"),TEXT("detente"),TEXT("para"),TEXT("arrête"),TEXT("arrête toi"),TEXT("stopp"),TEXT("pare"),TEXT("dur"),
        TEXT("остановись"),TEXT("توقف"),TEXT("停下"),TEXT("停止"),TEXT("止まって"),TEXT("멈춰"),TEXT("रुको"),TEXT("dừng lại")})) return ELaginaCommand::Stop;
    if(Is({TEXT("first person"),TEXT("first person view"),TEXT("first person mode"),TEXT("switch to first person"),TEXT("switch to first person view"),TEXT("go to first person"),TEXT("use first person"),TEXT("see through my eyes"),TEXT("eye view")})) return ELaginaCommand::FirstPerson;
    if(Is({TEXT("third person"),TEXT("third person view"),TEXT("third person mode"),TEXT("switch to third person"),TEXT("switch to third person view"),TEXT("go to third person"),TEXT("use third person"),TEXT("show my avatar")})) return ELaginaCommand::ThirdPerson;
    if(Is({TEXT("switch view"),TEXT("switch camera"),TEXT("change view"),TEXT("change camera"),TEXT("toggle view")})) return ELaginaCommand::SwitchView;
    if(Is({TEXT("move forward"),TEXT("walk forward"),TEXT("go forward"),TEXT("move forwards"),TEXT("walk forwards"),TEXT("walk ahead"),TEXT("go straight"),TEXT("walk straight"),TEXT("start walking"),TEXT("keep walking")})) return ELaginaCommand::Forward;
    if(Is({TEXT("move backward"),TEXT("move backwards"),TEXT("walk backward"),TEXT("walk backwards"),TEXT("go backward"),TEXT("go backwards"),TEXT("walk back"),TEXT("move back"),TEXT("back up")})) return ELaginaCommand::Backward;
    if(Is({TEXT("move left"),TEXT("walk left"),TEXT("step left"),TEXT("strafe left")})) return ELaginaCommand::Left;
    if(Is({TEXT("move right"),TEXT("walk right"),TEXT("step right"),TEXT("strafe right")})) return ELaginaCommand::Right;
    if(Is({TEXT("turn left"),TEXT("look left")})) return ELaginaCommand::TurnLeft;
    if(Is({TEXT("turn right"),TEXT("look right")})) return ELaginaCommand::TurnRight;
    if(Is({TEXT("turn around"),TEXT("look behind me")})) return ELaginaCommand::TurnAround;
    if(Is({TEXT("look up")})) return ELaginaCommand::LookUp;
    if(Is({TEXT("look down")})) return ELaginaCommand::LookDown;
    if(Is({TEXT("look ahead"),TEXT("look straight ahead"),TEXT("look forward")})) return ELaginaCommand::LookAhead;
    if(Is({TEXT("map"),TEXT("show map"),TEXT("show the map"),TEXT("overview")})) return ELaginaCommand::Map;
    if(Is({TEXT("hide map"),TEXT("close map"),TEXT("back to my avatar"),TEXT("return to my avatar")})) return ELaginaCommand::ReturnToAvatar;
    return ELaginaCommand::None;
}
