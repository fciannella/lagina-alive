// SPDX-License-Identifier: BSD-2-Clause
// Entrance, altar and stoas. Evidence/interpretation: docs/lagina/CIRCULATION-REVIEW.md.
#include "LaginaSanctuary.h"
#include "Dom/JsonObject.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "ProceduralMeshComponent.h"

namespace
{
FVector ReadVector(const TSharedPtr<FJsonObject>& D, const TCHAR* Key)
{
    const auto& V=D->GetArrayField(Key);
    return FVector(V[0]->AsNumber(),V[1]->AsNumber(),V.Num()>2?V[2]->AsNumber():0);
}
}

// Convex footprint with a flat or sloping top. Convex collision gives the curved
// entrance steps and approach embankment the same walkable surface as the art.
void ALaginaSanctuary::Solid(const TArray<FVector>& Top, float Bottom, int32 Material, bool bCollide)
{
    auto* Mesh=NewObject<UProceduralMeshComponent>(this);
    Mesh->SetupAttachment(RootComponent);Mesh->SetMobility(EComponentMobility::Static);
    TArray<FVector> V,N;TArray<int32> T;TArray<FVector2D> UV;
    auto Triangle=[&](FVector A,FVector B,FVector C)
    {
        const FVector Normal=FVector::CrossProduct(B-A,C-A).GetSafeNormal();
        const int32 I=V.Num();
        for(FVector P:{A,B,C}) {V.Add(P*100);N.Add(Normal);UV.Add(FVector2D(P.X,P.Y));}
        T.Append({I,I+2,I+1});
    };
    for(int32 I=1;I<Top.Num()-1;++I) Triangle(Top[0],Top[I],Top[I+1]);
    for(int32 I=0;I<Top.Num();++I)
    {
        const int32 J=(I+1)%Top.Num();
        const FVector A=Top[I], B=Top[J], C(A.X,A.Y,Bottom), D(B.X,B.Y,Bottom);
        Triangle(A,C,D);Triangle(A,D,B);
    }
    for(int32 I=1;I<Top.Num()-1;++I)
        Triangle(FVector(Top[0].X,Top[0].Y,Bottom),FVector(Top[I+1].X,Top[I+1].Y,Bottom),FVector(Top[I].X,Top[I].Y,Bottom));
    Mesh->bUseComplexAsSimpleCollision=false;
    Mesh->CreateMeshSection(0,V,T,N,UV,TArray<FColor>(),TArray<FProcMeshTangent>(),false);
    Mesh->SetMaterial(0,Materials[Material]);
    Mesh->SetCollisionProfileName(bCollide?TEXT("BlockAll"):TEXT("NoCollision"));
    Mesh->SetCanEverAffectNavigation(bCollide);
    if(bCollide)
    {
        TArray<FVector> Hull;
        for(FVector P:Top) {Hull.Add(P*100);Hull.Add(FVector(P.X,P.Y,Bottom)*100);}
        Mesh->AddCollisionConvexMesh(Hull);
    }
    Mesh->RegisterComponent();
}

void ALaginaSanctuary::StoneWall(FVector C, FVector Size, float Yaw, bool bDressed)
{
    const FRotator R(0,Yaw,0);
    Box(C,Size,1,true,R);
    const int32 Courses=FMath::Max(1,FMath::RoundToInt(Size.Z/.48f));
    const float Height=Size.Z/Courses;
    for(int32 Row=0;Row<Courses;++Row)
    {
        const float First=-Size.X/2-(Row%2)*.68f;
        for(float X=First;X<Size.X/2;X+=1.36f)
        {
            const float L=FMath::Max(X,-Size.X/2),H=FMath::Min(X+1.36f,Size.X/2);
            if(H-L<.04f) continue;
            for(int Side:{-1,1})
            {
                const FVector At=C+R.RotateVector(FVector((L+H)/2,Side*(Size.Y/2+.008),-Size.Z/2+(Row+.5)*Height));
                const FVector BlockSize(H-L-.012,.035,Height-.012);
                if(!bDressed || !Art(TEXT("SM_PorticoAshlar"),At,BlockSize/FVector(1.348,.055,.463),R,10))
                    Box(At,BlockSize,0,false,R);
            }
        }
    }
}

void ALaginaSanctuary::PavedWay(const TArray<FVector>& Points, float Width, bool bDressed)
{
    for(int32 I=1;I<Points.Num();++I)
    {
        const FVector A=Points[I-1],B=Points[I],Along=(B-A).GetSafeNormal();
        const FVector Across(-Along.Y,Along.X,0);
        const float Length=FVector::Dist(A,B),Yaw=Along.Rotation().Yaw;
        // Shallow joints are visual, not a succession of capsule obstacles.
        Box((A+B)/2+FVector(0,0,-.025),FVector(Length,Width,.09),1,true,FRotator(0,Yaw,0));
        const int32 Rows=FMath::CeilToInt(Length/.85f),Cols=FMath::Max(2,FMath::RoundToInt(Width/.65f));
        const float Step=Length/Rows,Bay=Width/Cols;
        for(int32 Row=0;Row<Rows;++Row) for(int32 Col=0;Col<Cols;++Col)
        {
            const FVector P=A+Along*((Row+.5f)*Step)+Across*((Col+.5f)*Bay-Width/2);
            const FVector At=P+FVector(0,0,.018),Slab(Step-.013,Bay-.013,.035);
            if(!bDressed || !Art(TEXT("SM_PorticoPaver"),At,Slab/FVector(1,1,.035),FRotator(0,Yaw,0),11))
                Box(At,Slab,((Row*7+Col*3)%11==0)?1:7,false,FRotator(0,Yaw,0));
        }
    }
}

void ALaginaSanctuary::BuildAltar(const TSharedPtr<FJsonObject>& D)
{
    const FVector C=ReadVector(D,TEXT("center"));
    const FRotator R(0,D->GetNumberField(TEXT("yaw")),0);
    const float Floor=D->GetNumberField(TEXT("floor")),ColumnHeight=D->GetNumberField(TEXT("column_height"));
    auto P=[&](FVector V){return C+R.RotateVector(V);};
    auto B=[&](FVector V,FVector S,int32 M=0,bool Collision=true){Box(P(V),S,M,Collision,R);};
    // Retain the traced footprint. Only the approach side has an ascending stair;
    // the three other faces are the raised podium, not concentric modern steps.
    B(FVector(0,0,.12),FVector(17,15,.24),1);
    B(FVector(.65,0,Floor/2),FVector(13.3,13.8,Floor));
    B(FVector(.65,0,Floor-.06),FVector(13.55,14.05,.12),8);
    for(int I=0;I<6;++I)
        B(FVector(-8.5+(I+.5)*.44,0,(I+1)*Floor/12),FVector(.46,4.6,(I+1)*Floor/6));
    for(int Side:{-1,1})
    {
        B(FVector(.55,Side*6.55,Floor+.70),FVector(13.0,.45,1.40));
        B(FVector(.55,Side*6.55,Floor+1.44),FVector(13.15,.62,.16),8);
        B(FVector(-5.95,Side*4.45,Floor+.70),FVector(.45,4.2,1.40));
        B(FVector(-5.95,Side*4.45,Floor+1.44),FVector(.62,4.3,.16),8);
    }
    B(FVector(6.95,0,Floor+.70),FVector(.45,13.55,1.4));
    B(FVector(6.95,0,Floor+1.44),FVector(.62,13.7,.16),8);
    // Corinthian form is a working restoration; scaled temple capitals are not
    // presented as measured copies of the altar's own architectural blocks.
    for(int Side:{-1,1}) for(int I=0;I<5;++I)
        Column(P(FVector(-4.9+I*2.675,Side*5.35,Floor)),ColumnHeight,.27,true);
    for(int I=-1;I<=1;++I) Column(P(FVector(5.8,I*2.675,Floor)),ColumnHeight,.27,true);
    for(int Side:{-1,1}) Column(P(FVector(-4.9,Side*2.675,Floor)),ColumnHeight,.27,true);
    const float Beam=Floor+ColumnHeight;
    for(int Side:{-1,1})
    {
        B(FVector(.45,Side*5.35,Beam+.16),FVector(11.5,.72,.32));
        B(FVector(.45,Side*5.35,Beam+.40),FVector(11.75,.95,.16),8,false);
        B(FVector(Side<0?-4.9:5.8,0,Beam+.16),FVector(.72,11.4,.32));
        B(FVector(Side<0?-4.9:5.8,0,Beam+.40),FVector(.95,11.65,.16),8,false);
    }
    // Open to the sky above the sacrificial table; no invented cult statue.
    B(FVector(1.4,0,Floor+.50),FVector(3.5,3.9,1),1);
    B(FVector(1.4,0,Floor+1.04),FVector(3.85,4.25,.18),8);
    for(float X:{-2.8f,3.5f}) for(int Side:{-1,1})
    {
        const FVector At(X,Side*8.1,0);
        B(At+FVector(0,0,.10),FVector(1.15,1.0,.20),1);
        B(At+FVector(0,0,.62),FVector(.78,.68,.85));
        B(At+FVector(0,0,1.08),FVector(1.05,.95,.15),8);
    }
}

void ALaginaSanctuary::BuildEntrance(const TSharedPtr<FJsonObject>& D)
{
    const FVector C=ReadVector(D,TEXT("center"));
    const int InnerSteps=D->GetIntegerField(TEXT("inner_steps")),OuterSteps=D->GetIntegerField(TEXT("outer_steps"));
    const float Floor=D->GetNumberField(TEXT("floor")),Rise=Floor/InnerSteps,Outer=Floor-OuterSteps*Rise;
    const float Tread=D->GetNumberField(TEXT("step_tread"));
    const float H=5.7;
    auto B=[&](FVector P,FVector S,int M=0,bool Collision=true){Box(C+P,S,M==8?12:(M==0||M==1||M==7)?10:M,Collision);};
    // Local +Y is the rounded exterior, -Y the sanctuary-facing stair.
    // A broad graded embankment joins the high exterior approach to the existing
    // earth court. Its slope/extent are landscape interpretation, not survey data.
    Solid({C+FVector(-13,4,Outer),C+FVector(13,4,Outer),C+FVector(13,12,Outer),C+FVector(-13,12,Outer)},-.03,2);
    Solid({C+FVector(-13,12,Outer),C+FVector(13,12,Outer),C+FVector(17,31,-.015),C+FVector(-17,31,-.015)},-.04,2);
    for(int Side:{-1,1})
    {
        TArray<FVector> Edge={C+FVector(Side*13,4,Outer),C+FVector(Side*22,4,-.015),
            C+FVector(Side*22,14,-.015),C+FVector(Side*13,12,Outer)};
        if(Side<0) {Swap(Edge[0],Edge[3]);Swap(Edge[1],Edge[2]);}
        Solid(Edge,-.04,2);
    }
    B(FVector(0,0,Floor/2),FVector(10.8,9,Floor),1);
    // Three real semicircular steps, with joints in their dressed stone treads.
    for(int I=0;I<OuterSteps;++I)
    {
        TArray<FVector> Arc;
        const float Radius=5.4+(OuterSteps-1-I)*Tread,Top=Outer+(I+1)*Rise;
        for(int J=0;J<=40;++J)
        {
            const float A=PI*J/40;
            Arc.Add(C+FVector(Radius*FMath::Cos(A),4.5+Radius*FMath::Sin(A),Top));
        }
        Solid(Arc,Outer-.02,11);
    }
    // Ten court-facing risers; tread depth remains a reconstruction parameter.
    for(int I=0;I<InnerSteps;++I)
        B(FVector(0,-4.5-(I+.5)*Tread,(InnerSteps-I)*Rise/2),FVector(10.8,Tread+.02,(InnerSteps-I)*Rise));
    PavedWay({C+FVector(0,-4,Floor+.005),C+FVector(0,3.9,Floor+.005)},8.9,true);
    PavedWay({C+FVector(0,10.85,Outer+.005),C+FVector(0,11.9,Outer+.005)},4.0,true);

    // Side walls/antae; an actual 2.6 m clear opening enters the west stoa.
    StoneWall(C+FVector(5.1,0,Floor+H/2),FVector(9,.55,H),90,true);
    for(const FVector2D Span:{FVector2D(-4.5,-.8),FVector2D(1.8,4.5)})
        StoneWall(C+FVector(-5.1,(Span.X+Span.Y)/2,Floor+H/2),FVector(Span.Y-Span.X,.55,H),90,true);
    B(FVector(-5.1,.5,Floor+4.85),FVector(.65,2.6,1.7));
    B(FVector(-5.1,.5,Floor+.05),FVector(.8,2.65,.10),8);
    for(float Y:{-.9f,1.9f}) B(FVector(-5.1,Y,Floor+2),FVector(.76,.22,4),8);
    B(FVector(-5.1,.5,Floor+4.08),FVector(.80,3.05,.22),8);

    // Monumental framed central portal, with two narrower side passages.
    for(float X:{-3.9f,-1.7f,1.7f,3.9f}) B(FVector(X,4.5,Floor+2.35),FVector(.6,.65,4.7));
    B(FVector(0,4.5,Floor+5.18),FVector(10.8,.70,1.04));
    for(float X:{-1.7f,1.7f})
        for(int Layer=0;Layer<3;++Layer) B(FVector(X,4.88+Layer*.025,Floor+2.35),FVector(.62-Layer*.10,.06,4.7),8,false);
    for(int Layer=0;Layer<3;++Layer) B(FVector(0,4.89+Layer*.03,Floor+4.76+Layer*.10),FVector(4.1+Layer*.16,.12,.12),8,false);
    for(int I=0;I<4;++I)
    {
        const float A=FMath::DegreesToRadians(20.f+I*46.6667f);
        Column(C+FVector(4.9*FMath::Cos(A),4.5+4.9*FMath::Sin(A),Floor),H,.36,false,true,10);
    }
    for(float X:{-1.75f,1.75f}) Column(C+FVector(X,-3.9,Floor),H,.36,false,true,10);
    for(int Side:{-1,1})
    {
        B(FVector(Side*5.1,0,Floor+H+.18),FVector(.80,9.3,.36));
        B(FVector(Side*5.1,0,Floor+H+.43),FVector(1.0,9.5,.14),8,false);
    }
    B(FVector(0,-3.9,Floor+H+.18),FVector(10.8,.80,.36));
    B(FVector(0,-3.9,Floor+H+.43),FVector(11.15,1.0,.14),8,false);
    // Wedge-shaped curved entablature blocks follow the apse without square gaps.
    for(int J=0;J<32;++J) for(int Band=0;Band<2;++Band)
    {
        const float A=PI*J/32,Z=Floor+H+(Band?.50f:.36f);
        const float Inner=Band?4.40f:4.55f,OuterRadius=Band?5.48f:5.30f;
        TArray<FVector> Ring;
        for(FVector2D Polar:{FVector2D(Inner,A),FVector2D(OuterRadius,A),FVector2D(OuterRadius,A+PI/32),FVector2D(Inner,A+PI/32)})
            Ring.Add(C+FVector(Polar.X*FMath::Cos(Polar.Y),4.5+Polar.X*FMath::Sin(Polar.Y),Z));
        Solid(Ring,Floor+H+(Band?.36f:0),Band?8:0,false);
    }
    Roof(C+FVector(0,0,Floor+H+.53),9.6,11.5,1.85,90);
    // Close the court-facing gable, keeping the roof and portico structurally
    // legible. This plain tympanum has no conjectural narrative sculpture.
    auto* Gable=NewObject<UProceduralMeshComponent>(this);
    Gable->SetupAttachment(RootComponent);Gable->SetMobility(EComponentMobility::Static);
    TArray<FVector> G;
    for(float Y:{-4.04f,-3.76f})
        for(FVector V:{FVector(-5.35,Y,Floor+H+.53),FVector(5.35,Y,Floor+H+.53),FVector(0,Y,Floor+H+2.25)}) G.Add((C+V)*100);
    const TArray<int32> GT={0,2,1,3,4,5};
    const TArray<FVector> GN={FVector(0,-1,0),FVector(0,-1,0),FVector(0,-1,0),FVector(0,1,0),FVector(0,1,0),FVector(0,1,0)};
    Gable->CreateMeshSection(0,G,GT,GN,TArray<FVector2D>(),TArray<FColor>(),TArray<FProcMeshTangent>(),false);
    Gable->SetMaterial(0,Materials[0]);Gable->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Gable->SetCanEverAffectNavigation(false);Gable->RegisterComponent();
    for(int Side:{-1,1})
    {
        const FVector Start=C+FVector(Side*5.5,-4.10,Floor+H+.54),End=C+FVector(0,-4.10,Floor+H+2.32);
        Box((Start+End)/2,FVector(FVector::Dist(Start,End),.20,.16),8,false,(End-Start).Rotation());
    }
    // Half-conical tiled roof over the rounded porch; profile is interpretive.
    TArray<FVector> RoofArc={C+FVector(0,4.5,Floor+H+2.38)};
    for(int J=0;J<=48;++J)
    {
        const float A=PI*J/48;
        RoofArc.Add(C+FVector(5.75*FMath::Cos(A),4.5+5.75*FMath::Sin(A),Floor+H+.53));
    }
    Solid(RoofArc,Floor+H+.40,3,false);
    for(int J=0;J<=24;++J)
    {
        const float A=PI*J/24;
        const FVector Start=C+FVector(0,4.5,Floor+H+2.43),End=C+FVector(5.78*FMath::Cos(A),4.5+5.78*FMath::Sin(A),Floor+H+.58);
        Box((Start+End)/2,FVector(FVector::Dist(Start,End),.065,.045),9,false,(End-Start).Rotation());
    }
    for(float Radius=.65;Radius<5.7;Radius+=.52)
        for(int J=0;J<48;++J)
        {
            const float A=PI*(J+.5)/48,Z=Floor+H+2.38-1.85*Radius/5.75+.025;
            Box(C+FVector(Radius*FMath::Cos(A),4.5+Radius*FMath::Sin(A),Z),
                FVector(Radius*PI/48+.008,.035,.025),9,false,FRotator(0,FMath::RadiansToDegrees(A)+90,0));
        }
    // Join at the upper terrace through the side door, rather than a dead end.
    const FVector Join(50.2,44.95,Floor);
    Box((Join+C+FVector(-5.1,.5,Floor))/2+FVector(0,0,-.10),FVector(3.5,2.6,.20),7);
    TArray<FVector> Way;
    for(const auto& V:Layout->GetArrayField(TEXT("processional_path")))
    {
        const auto& A=V->AsArray();Way.Add(FVector(A[0]->AsNumber(),A[1]->AsNumber(),.035));
    }
    PavedWay(Way,4.0);
}

void ALaginaSanctuary::BuildStoa(const TSharedPtr<FJsonObject>& D)
{
    const FVector A=ReadVector(D,TEXT("start")),B=ReadVector(D,TEXT("end"));
    const FVector Along=(B-A).GetSafeNormal(),Across(-Along.Y,Along.X,0),C=(A+B)/2;
    const float Length=(B-A).Size(),Width=D->GetNumberField(TEXT("width")),Floor=D->GetNumberField(TEXT("floor"));
    const FString Id=D->GetStringField(TEXT("id"));
    const bool bSeating=Id==TEXT("west");
    const float Inward=Id==TEXT("north")||bSeating?-1.f:1.f,Yaw=Along.Rotation().Yaw;
    const FRotator R(0,Yaw,0);
    auto P=[&](float U,float V,float Z){return A+Along*U+Across*V+FVector(0,0,Z);};
    auto Block=[&](float U,float V,float Z,FVector Size,int M=0,bool Collision=false){Box(P(U,V,Z),Size,M,Collision,R);};
    Block(Length/2,0,Floor/2,FVector(Length,Width,Floor),1,true);
    Block(Length/2,0,Floor-.025,FVector(Length-.10,Width-.45,.065),2);
    if(Id==TEXT("south"))
    {
        const auto Gate=Layout->GetObjectField(TEXT("south_gateway"));
        const FVector G=ReadVector(Gate,TEXT("center"));
        const float U=FVector::DotProduct(G-A,Along),Half=2.86;
        // The two passages are real openings in the peribolos/stoa wall.
        for(FVector2D Span:{FVector2D(0,U-Half),FVector2D(U+Half,Length)})
            StoneWall(P((Span.X+Span.Y)/2,-Inward*(Width/2-.2),Floor+2.8),FVector(Span.Y-Span.X,.45,5.6),Yaw);
    }
    else StoneWall(C-Across*(Inward*(Width/2-.2))+FVector(0,0,Floor+2.8),FVector(Length,.45,5.6),Yaw);
    const float Front=Inward*(Width/2-.8);
    const int Bays=FMath::Max(1,FMath::RoundToInt((Length-3)/2.7f));
    const float Spacing=(Length-3)/Bays;
    for(int I=0;I<=Bays;++I)
    {
        const float U=1.5+I*Spacing;
        Column(P(U,Front,Floor),4.8,.30,false);
        // Exposed transverse timber and longitudinal purlins support the tiles.
        const float Back=-Inward*(Width/2-.5),Face=Front-Inward*.42;
        Block(U,(Back+Face)/2,Floor+5.18,FVector(.18,FMath::Abs(Back-Face),.23),4);
    }
    Block(Length/2,Front,Floor+4.94,FVector(Length,.78,.28));
    Block(Length/2,Front,Floor+5.115,FVector(Length,.86,.07),8);
    Block(Length/2,Front,Floor+5.35,FVector(Length,.69,.40));
    Block(Length/2,Front,Floor+5.60,FVector(Length,1.03,.12),8);
    Block(Length/2,Front,Floor+5.73,FVector(Length+0.2,1.12,.14));
    // Gider 2012 fig.19: four triglyph intervals per column bay, plain metopes.
    for(int I=0;I<=Bays*4;++I)
    {
        const float U=1.5+I*Spacing/4,V=Front+Inward*.38;
        Block(U,V,Floor+5.35,FVector(.28,.10,.38),8);
        for(int J=-1;J<=1;++J) Block(U+J*.083,V+Inward*.055,Floor+5.35,FVector(.042,.035,.30));
        Block(U,V,Floor+5.055,FVector(.30,.15,.045),8);
        for(int J=0;J<6;++J) Block(U+(J-2.5)*.044,V,Floor+5.018,FVector(.025,.065,.045));
    }
    for(float U=.10;U<Length;U+=.16) Block(U,Front+Inward*.47,Floor+5.66,FVector(.075,.12,.065),8);
    for(float V=-Width/2+.5;V<Width/2;V+=1.2)
        Block(Length/2,V,Floor+5.36+1.3*(1-FMath::Abs(V)/(Width/2+.5)),FVector(Length,.13,.15),4);
    Roof(C+FVector(0,0,Floor+5.5),Length+1,Width+1,1.3,Yaw);
    // Small, deterministic marble chips embedded in the compacted-earth floor.
    FRandomStream Random(GetTypeHash(Id));
    for(int I=0;I<Length*Width/2;++I)
    {
        const float U=Random.FRandRange(.25,Length-.25),V=Random.FRandRange(-Width/2+.65,Width/2-.65);
        Box(P(U,V,Floor+.011),FVector(Random.FRandRange(.025,.085),Random.FRandRange(.02,.055),.018),I%3?7:0,false,FRotator(0,Random.FRandRange(0,180),0));
    }
    if(!bSeating)
    {
        for(int I=0;I<2;++I) Block(Length/2,Inward*(Width/2+(I+.5)*.40),(2-I)*Floor/4,FVector(Length,.42,(2-I)*Floor/2),0,true);
        return;
    }
    // Five seating tiers. Aisles split each seat rise into two walkable risers;
    // visitors can ascend without jumping or invisible ramps over the benches.
    const int Sections=FMath::Max(1,FMath::RoundToInt(Length/13.5f));
    const float Section=Length/Sections,Aisle=1.8,SeatRise=Floor/5;
    for(int S=0;S<Sections;++S)
    {
        const float U=(S+.5)*Section;
        for(int I=0;I<5;++I)
        {
            const float Top=(5-I)*SeatRise,V=Inward*(Width/2+(I+.5)*.85);
            Block(U,V,Top/2,FVector(Section-Aisle,.86,Top),0,true);
            Block(U,V,Top-.04,FVector(Section-Aisle+.015,.90,.08),8);
        }
    }
    for(int S=0;S<=Sections;++S)
    {
        const float U=S*Section,W=(S==0||S==Sections)?Aisle/2:Aisle;
        const float Mid=S==0?W/2:S==Sections?Length-W/2:U;
        for(int I=0;I<10;++I)
        {
            const float Top=(10-I)*Floor/10;
            Block(Mid,Inward*(Width/2+(I+.5)*.425),Top/2,FVector(W,.435,Top),0,true);
        }
    }
}
